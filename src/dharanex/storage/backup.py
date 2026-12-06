"""DHARANEX Staged Atomic Backup & Verified Restore Engine (BKUP-01).

Produces consistent, recoverable backups of SQLite (WAL-safe online .backup())
and the local content-addressed vault using staging directories, SHA-256
manifests, pre-publication verification, and atomic directory swaps.
Restores stage and verify SQLite integrity + vault checksums + audit before
touching active data.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from dharanex.vault.audit import run_vault_audit
from dharanex.vault.manager import compute_sha256


class BackupError(RuntimeError):
    """Raised when backup staging or publication fails."""


class RestoreError(RuntimeError):
    """Raised when staged restore verification or activation fails."""


class BackupFileEntry(BaseModel):
    model_config = ConfigDict(frozen=True)

    relative_path: str
    sha256: str
    size_bytes: int


class BackupManifest(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: str = "1.0"
    created_at: str
    db_filename: str
    db_sha256: str
    db_size_bytes: int
    vault_files: List[BackupFileEntry] = Field(default_factory=list)
    completed: bool = False


class RestoreResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    verified: bool
    restored_db_path: str
    restored_vault_dir: str
    files_verified: int


def _hash_file(path: Path) -> tuple[str, int]:
    size = path.stat().st_size
    with open(path, "rb") as f:
        digest = compute_sha256(f)
    return digest, size


class BackupManager:
    """Manages staged, manifest-verified atomic backups and restores."""

    def create_backup(
        self,
        db_path: Path,
        vault_dir: Path,
        backup_dir: Path,
    ) -> BackupManifest:
        """Create a consistent WAL-safe SQLite + vault backup via staging and atomic publish."""
        src_db = Path(db_path).resolve()
        src_vault = Path(vault_dir).resolve()
        target_dir = Path(backup_dir).resolve()

        if not src_db.is_file():
            raise BackupError(f"Source database not found: {src_db}")
        if target_dir.exists():
            raise BackupError(f"Target backup directory already exists: {target_dir}")

        target_dir.parent.mkdir(parents=True, exist_ok=True)
        staging_dir = Path(
            tempfile.mkdtemp(prefix=".backup_staging_", dir=str(target_dir.parent))
        )

        try:
            staged_db = staging_dir / src_db.name
            staged_vault = staging_dir / "vault"
            staged_vault.mkdir(parents=True, exist_ok=True)

            # 1. Online WAL-safe SQLite backup
            src_conn = sqlite3.connect(str(src_db), timeout=10.0)
            dst_conn = sqlite3.connect(str(staged_db), timeout=10.0)
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()

            # 2. Copy vault files preserving hierarchy
            vault_entries: List[BackupFileEntry] = []
            if src_vault.exists():
                for root, _, filenames in os.walk(src_vault):
                    cur = Path(root)
                    for fname in filenames:
                        src_file = cur / fname
                        rel = src_file.relative_to(src_vault)
                        dst_file = staged_vault / rel
                        dst_file.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_file, dst_file)

                        f_sha, f_size = _hash_file(dst_file)
                        vault_entries.append(
                            BackupFileEntry(
                                relative_path=rel.as_posix(),
                                sha256=f_sha,
                                size_bytes=f_size,
                            )
                        )

            db_sha, db_size = _hash_file(staged_db)

            # 3. Verify staged DB integrity before finalizing manifest
            chk_conn = sqlite3.connect(str(staged_db))
            try:
                res = chk_conn.execute("PRAGMA integrity_check;").fetchone()
                if not res or res[0].lower() != "ok":
                    raise BackupError(f"Staged SQLite integrity check failed: {res}")
            finally:
                chk_conn.close()

            manifest = BackupManifest(
                created_at=datetime.now(timezone.utc).isoformat(),
                db_filename=src_db.name,
                db_sha256=db_sha,
                db_size_bytes=db_size,
                vault_files=vault_entries,
                completed=True,
            )
            manifest_path = staging_dir / "backup_manifest.json"
            manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

            # 4. Atomic publication
            os.replace(staging_dir, target_dir)
            return manifest
        except Exception as exc:
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
            if isinstance(exc, BackupError):
                raise
            raise BackupError(f"Backup failed during staging: {exc}") from exc

    def restore_backup(
        self,
        backup_dir: Path,
        target_db_path: Path,
        target_vault_dir: Path,
        staging_root: Optional[Path] = None,
    ) -> RestoreResult:
        """Stage and verify backup completely before activating over target DB and vault."""
        src_backup = Path(backup_dir).resolve()
        dst_db = Path(target_db_path).resolve()
        dst_vault = Path(target_vault_dir).resolve()

        manifest_path = src_backup / "backup_manifest.json"
        if not manifest_path.is_file():
            raise RestoreError(f"Missing backup_manifest.json in {src_backup}")

        try:
            manifest = BackupManifest.model_validate_json(
                manifest_path.read_text(encoding="utf-8")
            )
        except Exception as exc:
            raise RestoreError(f"Invalid or corrupt backup manifest: {exc}") from exc

        if not manifest.completed:
            raise RestoreError("Backup manifest is incomplete (completed=False)")

        stage_parent = Path(staging_root).resolve() if staging_root else dst_db.parent
        stage_parent.mkdir(parents=True, exist_ok=True)
        restore_stage = Path(
            tempfile.mkdtemp(prefix=".restore_staging_", dir=str(stage_parent))
        )

        try:
            staged_db = restore_stage / manifest.db_filename
            staged_vault = restore_stage / "vault"
            staged_vault.mkdir(parents=True, exist_ok=True)

            backup_db = src_backup / manifest.db_filename
            if not backup_db.is_file():
                raise RestoreError(f"Backup database file missing: {backup_db}")
            shutil.copy2(backup_db, staged_db)

            # 1. Verify DB SHA-256 & PRAGMA integrity_check
            actual_db_sha, _ = _hash_file(staged_db)
            if actual_db_sha != manifest.db_sha256:
                raise RestoreError("Database checksum mismatch against manifest")

            chk_conn = sqlite3.connect(str(staged_db))
            try:
                res = chk_conn.execute("PRAGMA integrity_check;").fetchone()
                if not res or res[0].lower() != "ok":
                    raise RestoreError(f"Staged DB integrity_check failed: {res}")
            finally:
                chk_conn.close()

            # 2. Copy & verify all vault files from manifest
            backup_vault = src_backup / "vault"
            for entry in manifest.vault_files:
                src_f = backup_vault / entry.relative_path
                if not src_f.is_file():
                    raise RestoreError(f"Missing vault file in backup: {entry.relative_path}")
                dst_f = staged_vault / entry.relative_path
                dst_f.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_f, dst_f)

                actual_sha, actual_size = _hash_file(dst_f)
                if actual_sha != entry.sha256 or actual_size != entry.size_bytes:
                    raise RestoreError(
                        f"Checksum mismatch on vault file {entry.relative_path}"
                    )

            # 3. Run full vault integrity audit on staged vault
            audit_report = run_vault_audit(staged_vault)
            if audit_report.total_compromised_files > 0 or audit_report.issues:
                raise RestoreError(
                    f"Staged vault audit failed: {len(audit_report.issues)} issue(s)"
                )

            # 4. All verifications passed — activate over target DB & vault
            dst_db.parent.mkdir(parents=True, exist_ok=True)
            # Remove stale WAL/SHM files before replacing SQLite DB
            for suffix in ("-wal", "-shm"):
                wal_file = Path(f"{dst_db}{suffix}")
                if wal_file.exists():
                    wal_file.unlink()
            os.replace(staged_db, dst_db)

            old_vault_tmp: Optional[Path] = None
            if dst_vault.exists():
                old_vault_tmp = Path(
                    tempfile.mkdtemp(prefix=".old_vault_", dir=str(dst_vault.parent))
                )
                shutil.rmtree(old_vault_tmp)
                os.replace(dst_vault, old_vault_tmp)

            os.replace(staged_vault, dst_vault)
            if old_vault_tmp and old_vault_tmp.exists():
                shutil.rmtree(old_vault_tmp, ignore_errors=True)

            return RestoreResult(
                verified=True,
                restored_db_path=str(dst_db),
                restored_vault_dir=str(dst_vault),
                files_verified=len(manifest.vault_files) + 1,
            )
        except Exception as exc:
            if isinstance(exc, RestoreError):
                raise
            raise RestoreError(f"Restore failed during staging: {exc}") from exc
        finally:
            if restore_stage.exists():
                shutil.rmtree(restore_stage, ignore_errors=True)
