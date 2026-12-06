"""Unit tests for staged atomic backup and verified restore (BKUP-01)."""

import json
from pathlib import Path
import sqlite3
import pytest

from dharanex.storage.backup import BackupError, BackupManager, RestoreError
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.vault.manager import VaultManager
from dharanex.vault.sidecar import DocumentSidecar, export_sidecar
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def _seed_active_state(base_dir: Path) -> tuple[Path, Path, str]:
    """Create an active SQLite DB and Vault with one valid document + sidecar."""
    db_path = base_dir / "active" / "dharanex.db"
    vault_dir = base_dir / "active" / "vault"
    conn = get_database_connection(db_path)
    initialize_schema(conn)
    conn.execute(
        "INSERT INTO audit_logs (id, event_type, target_path, status, details, timestamp) "
        "VALUES ('log-1', 'INGEST', 'vault/test.pdf', 'OK', 'initial', '2026-12-06T00:00:00Z')"
    )
    conn.close()

    vault = VaultManager(vault_dir)
    obj = vault.store_content_object(
        content=b"%PDF-1.4\nAuthentic Active Legal Artifact\n",
        jurisdiction="sci",
        doc_type="judgment",
        year=2024,
        ext="pdf",
        mime_type="application/pdf",
    )
    sidecar_path = obj.vault_path.parent / f"{obj.vault_path.name}.meta.json"
    export_sidecar(
        sidecar_path,
        DocumentSidecar(
            sha256=obj.sha256,
            file_size_bytes=obj.file_size_bytes,
            mime_type="application/pdf",
            acquisition_timestamp="2026-12-06T00:00:00Z",
            source_url="https://scr.sci.gov.in/test.pdf",
            collector_version="0.1.0",
            collection_method="MANUAL_IMPORT",
            license_type="OGDL_INDIA",
        ),
    )
    return db_path, vault_dir, obj.sha256


def test_staged_atomic_backup_and_verified_restore(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """Full round-trip: backup -> mutate active -> restore -> verify exact original state."""
    db_path, vault_dir, sha256 = _seed_active_state(tmp_path)
    backup_target = tmp_path / "backups" / "snap_01"

    mgr = BackupManager()
    manifest = mgr.create_backup(db_path=db_path, vault_dir=vault_dir, backup_dir=backup_target)

    assert manifest.completed is True
    assert (backup_target / "backup_manifest.json").is_file()
    assert (backup_target / "dharanex.db").is_file()
    assert len(manifest.vault_files) == 2  # payload + .meta.json

    # Mutate active DB (simulate accidental deletion/corruption)
    conn = get_database_connection(db_path)
    conn.execute("DELETE FROM audit_logs")
    conn.close()

    # Restore from backup
    restore_result = mgr.restore_backup(
        backup_dir=backup_target,
        target_db_path=db_path,
        target_vault_dir=vault_dir,
        staging_root=tmp_path / "staging",
    )
    assert restore_result.verified is True

    # Confirm original row is back
    conn_after = get_database_connection(db_path)
    rows = conn_after.execute("SELECT id FROM audit_logs").fetchall()
    conn_after.close()
    assert [r["id"] for r in rows] == ["log-1"]


def test_restore_fails_on_incomplete_manifest_leaves_active_untouched(tmp_path: Path):
    """Incomplete manifest (completed=False) aborts restore and leaves active DB & vault untouched."""
    db_path, vault_dir, _ = _seed_active_state(tmp_path)
    backup_target = tmp_path / "backups" / "snap_incomplete"
    mgr = BackupManager()
    mgr.create_backup(db_path=db_path, vault_dir=vault_dir, backup_dir=backup_target)

    # Mark manifest incomplete (simulating interrupted backup)
    manifest_path = backup_target / "backup_manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["completed"] = False
    manifest_path.write_text(json.dumps(data), encoding="utf-8")

    # Add a marker row to active DB to prove it stays untouched
    conn = get_database_connection(db_path)
    conn.execute(
        "INSERT INTO audit_logs (id, event_type, target_path, status, details, timestamp) "
        "VALUES ('active-marker', 'TEST', 'p', 'OK', 'keep', '2026-12-06T00:00:00Z')"
    )
    conn.close()

    with pytest.raises(RestoreError, match="incomplete"):
        mgr.restore_backup(
            backup_dir=backup_target,
            target_db_path=db_path,
            target_vault_dir=vault_dir,
            staging_root=tmp_path / "staging",
        )

    conn_check = get_database_connection(db_path)
    ids = {r["id"] for r in conn_check.execute("SELECT id FROM audit_logs").fetchall()}
    conn_check.close()
    assert "active-marker" in ids


def test_restore_fails_on_corrupted_vault_object_leaves_active_untouched(tmp_path: Path):
    """Corrupted vault file in backup aborts restore during staging verification."""
    db_path, vault_dir, sha256 = _seed_active_state(tmp_path)
    backup_target = tmp_path / "backups" / "snap_corrupt"
    mgr = BackupManager()
    mgr.create_backup(db_path=db_path, vault_dir=vault_dir, backup_dir=backup_target)

    # Corrupt payload inside backup vault
    pdf_files = list((backup_target / "vault").rglob("*.pdf"))
    assert len(pdf_files) == 1
    pdf_files[0].write_bytes(b"CORRUPTED BYTES")

    # Add marker to active DB
    conn = get_database_connection(db_path)
    conn.execute(
        "INSERT INTO audit_logs (id, event_type, target_path, status, details, timestamp) "
        "VALUES ('active-marker-2', 'TEST', 'p', 'OK', 'keep', '2026-12-06T00:00:00Z')"
    )
    conn.close()

    with pytest.raises(RestoreError, match="Checksum mismatch|audit failed"):
        mgr.restore_backup(
            backup_dir=backup_target,
            target_db_path=db_path,
            target_vault_dir=vault_dir,
            staging_root=tmp_path / "staging",
        )

    conn_check = get_database_connection(db_path)
    ids = {r["id"] for r in conn_check.execute("SELECT id FROM audit_logs").fetchall()}
    conn_check.close()
    assert "active-marker-2" in ids


def test_interrupted_backup_does_not_publish_partial_backup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """If an error occurs mid-backup during staging, final backup_dir is never published."""
    db_path, vault_dir, _ = _seed_active_state(tmp_path)
    backup_target = tmp_path / "backups" / "snap_interrupted"
    mgr = BackupManager()

    def _fail_copy(*args, **kwargs):
        raise OSError("Simulated disk interruption during vault copy")

    monkeypatch.setattr("dharanex.storage.backup.shutil.copy2", _fail_copy)

    with pytest.raises(BackupError, match="Simulated disk interruption"):
        mgr.create_backup(db_path=db_path, vault_dir=vault_dir, backup_dir=backup_target)

    assert not backup_target.exists()
