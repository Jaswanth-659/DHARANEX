"""Unit tests for reproducible sidecar engine and stream-based vault audit tool."""

from datetime import datetime, timezone
from pathlib import Path
import pytest
from dharanex.vault.manager import VaultManager
from dharanex.vault.sidecar import DocumentSidecar, export_sidecar, load_sidecar
from dharanex.vault.audit import AuditIssueType, run_vault_audit


def test_sidecar_serialization(tmp_path: Path):
    """Writes and parses .meta.json with all provenance, licensing, and digital signature fields per D-06 and D-14."""
    sidecar_path = tmp_path / "test_doc.pdf.meta.json"
    now_iso = datetime.now(timezone.utc).isoformat()
    sidecar = DocumentSidecar(
        sha256="23a1ec6b48f04c9fb8a4b787e081550bdf213fb45ba4044e4bca462f490529c1",
        file_size_bytes=1024,
        mime_type="application/pdf",
        acquisition_timestamp=now_iso,
        source_url="https://sci.gov.in/judgment/2024/123.pdf",
        collector_version="0.1.0",
        collection_method="DIRECT_DOWNLOAD",
        license_type="OGDL_INDIA",
        license_terms_url="https://data.gov.in/open-government-data-license-india",
        signature_status="VALID_DIGITAL_SIGNATURE",
        signature_evidence={"signer": "Supreme Court Registry CA", "valid_until": "2026-12-31"},
    )

    export_sidecar(sidecar_path, sidecar)
    assert sidecar_path.exists()

    loaded = load_sidecar(sidecar_path)
    assert loaded.sha256 == sidecar.sha256
    assert loaded.license_type == "OGDL_INDIA"
    assert loaded.signature_status == "VALID_DIGITAL_SIGNATURE"
    assert loaded.signature_evidence["signer"] == "Supreme Court Registry CA"


def test_vault_audit_all_clean(tmp_path: Path):
    """Audit over valid vault directory reports 100% integrity with zero errors."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    sample_content = b"Valid uncorrupted judgment bytes for audit test"
    obj = vault.store_content_object(
        content=sample_content,
        jurisdiction="sci",
        doc_type="judgment",
        year=2024,
        ext="pdf",
        mime_type="application/pdf",
    )

    sidecar = DocumentSidecar(
        sha256=obj.sha256,
        file_size_bytes=obj.file_size_bytes,
        mime_type=obj.mime_type,
        acquisition_timestamp=datetime.now(timezone.utc).isoformat(),
        source_url="https://sci.gov.in/test.pdf",
        collector_version="0.1.0",
        collection_method="DIRECT_DOWNLOAD",
        license_type="OGDL_INDIA",
        signature_status="UNVERIFIED",
    )
    sidecar_path = obj.vault_path.with_suffix(".pdf.meta.json")
    export_sidecar(sidecar_path, sidecar)

    report = run_vault_audit(tmp_path / "vault")
    assert report.total_files_scanned == 1
    assert report.total_valid_files == 1
    assert report.total_compromised_files == 0
    assert len(report.issues) == 0


def test_vault_audit_detects_tampering(tmp_path: Path):
    """Altering a single byte in a vault file triggers HASH_MISMATCH in audit results per VAULT-03."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    sample_content = b"Original bytes before malicious tampering"
    obj = vault.store_content_object(
        content=sample_content,
        jurisdiction="delhi",
        doc_type="judgment",
        year=2024,
        ext="pdf",
    )
    sidecar_path = obj.vault_path.with_suffix(".pdf.meta.json")
    sidecar = DocumentSidecar(
        sha256=obj.sha256,
        file_size_bytes=obj.file_size_bytes,
        mime_type="application/pdf",
        acquisition_timestamp=datetime.now(timezone.utc).isoformat(),
        source_url="https://delhihighcourt.nic.in/test.pdf",
        collector_version="0.1.0",
        collection_method="DIRECT_DOWNLOAD",
        license_type="PUBLIC_DOMAIN",
        signature_status="UNVERIFIED",
    )
    export_sidecar(sidecar_path, sidecar)

    # Maliciously tamper with file
    with open(obj.vault_path, "wb") as f:
        f.write(b"Tampered bytes altered after acquisition!")

    report = run_vault_audit(tmp_path / "vault")
    assert report.total_files_scanned == 1
    assert report.total_compromised_files == 1
    assert any(i.issue_type == AuditIssueType.HASH_MISMATCH for i in report.issues)


def test_vault_audit_detects_missing_sidecar(tmp_path: Path):
    """Vault files lacking .meta.json are reported as MISSING_SIDECAR."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    vault.store_content_object(
        content=b"Some content without sidecar",
        jurisdiction="bombay",
        doc_type="order",
        year=2023,
        ext="pdf",
    )

    report = run_vault_audit(tmp_path / "vault")
    assert any(i.issue_type == AuditIssueType.MISSING_SIDECAR for i in report.issues)


def test_vault_audit_detects_orphaned_sidecar(tmp_path: Path):
    """.meta.json files lacking corresponding payload files are reported as ORPHANED_SIDECAR."""
    orphan_dir = tmp_path / "vault" / "sci" / "judgment" / "2024" / "ab"
    orphan_dir.mkdir(parents=True, exist_ok=True)
    orphan_sidecar_path = orphan_dir / "abcdef1234567890.pdf.meta.json"
    sidecar = DocumentSidecar(
        sha256="abcdef1234567890",
        file_size_bytes=500,
        mime_type="application/pdf",
        acquisition_timestamp=datetime.now(timezone.utc).isoformat(),
        source_url="https://sci.gov.in/missing.pdf",
        collector_version="0.1.0",
        collection_method="DIRECT_DOWNLOAD",
        license_type="OGDL_INDIA",
        signature_status="UNVERIFIED",
    )
    export_sidecar(orphan_sidecar_path, sidecar)

    report = run_vault_audit(tmp_path / "vault")
    assert any(i.issue_type == AuditIssueType.ORPHANED_SIDECAR for i in report.issues)


def test_vault_audit_detects_metadata_discrepancy(tmp_path: Path):
    """Discrepancy between sidecar JSON and DB mock canonical record produces METADATA_DISCREPANCY per D-07."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    sample_content = b"Content with DB discrepancy"
    obj = vault.store_content_object(
        content=sample_content,
        jurisdiction="sci",
        doc_type="judgment",
        year=2024,
        ext="pdf",
    )
    sidecar_path = obj.vault_path.with_suffix(".pdf.meta.json")
    sidecar = DocumentSidecar(
        sha256=obj.sha256,
        file_size_bytes=obj.file_size_bytes,
        mime_type="application/pdf",
        acquisition_timestamp=datetime.now(timezone.utc).isoformat(),
        source_url="https://sci.gov.in/url_sidecar.pdf",
        collector_version="0.1.0",
        collection_method="DIRECT_DOWNLOAD",
        license_type="OGDL_INDIA",
        signature_status="UNVERIFIED",
    )
    export_sidecar(sidecar_path, sidecar)

    # Mock DB verification map where db has a different source URL for this sha256
    db_records = {
        obj.sha256: {
            "source_url": "https://sci.gov.in/url_database_canonical.pdf",
            "license_type": "OGDL_INDIA",
        }
    }

    report = run_vault_audit(tmp_path / "vault", canonical_records_map=db_records)
    assert any(i.issue_type == AuditIssueType.METADATA_DISCREPANCY for i in report.issues)
