"""Unit tests for content-addressed filesystem vault manager."""

import os
from pathlib import Path
import pytest
from dharanex.vault.manager import ContentObject, VaultManager, compute_sha256


def test_compute_sha256():
    """Verify SHA-256 calculation on bytes and stream."""
    import io
    sample = b"DHARANEX Legal Intelligence Test Payload"
    expected = "23a1ec6b48f04c9fb8a4b787e081550bdf213fb45ba4044e4bca462f490529c1"
    # Test bytes
    digest_bytes = compute_sha256(sample)
    assert digest_bytes == expected
    # Test stream
    stream = io.BytesIO(sample)
    digest_stream = compute_sha256(stream)
    assert digest_stream == expected


def test_store_and_retrieve_content_object(tmp_path: Path):
    """Computes SHA-256 and writes file to {vault_root}/{jurisdiction}/{doc_type}/{year}/{prefix}/{sha256}.{ext} per D-05."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    sample_content = b"Official Supreme Court of India Judgment 2024 INSC 123"

    obj = vault.store_content_object(
        content=sample_content,
        jurisdiction="sci",
        doc_type="judgment",
        year=2024,
        ext="pdf",
        mime_type="application/pdf",
    )

    expected_sha = compute_sha256(sample_content)
    assert obj.sha256 == expected_sha
    assert obj.file_size_bytes == len(sample_content)
    assert obj.mime_type == "application/pdf"
    assert obj.vault_path.exists()
    assert str(tmp_path / "vault" / "sci" / "judgment" / "2024" / expected_sha[:2] / f"{expected_sha}.pdf") == str(obj.vault_path)

    # Retrieve and verify bytes
    retrieved = vault.retrieve_content_object(obj.vault_path)
    assert retrieved == sample_content


def test_content_deduplication(tmp_path: Path):
    """Multiple calls with identical content return existing ContentObject without re-writing files."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    sample_content = b"Identical Judgment Bytes Repeated Storage"

    obj1 = vault.store_content_object(
        content=sample_content,
        jurisdiction="sci",
        doc_type="judgment",
        year=2024,
        ext="pdf",
        mime_type="application/pdf",
    )
    mtime1 = obj1.vault_path.stat().st_mtime_ns

    # Store again
    obj2 = vault.store_content_object(
        content=sample_content,
        jurisdiction="sci",
        doc_type="judgment",
        year=2024,
        ext="pdf",
        mime_type="application/pdf",
    )
    mtime2 = obj2.vault_path.stat().st_mtime_ns

    assert obj1.sha256 == obj2.sha256
    assert obj1.vault_path == obj2.vault_path
    assert mtime1 == mtime2  # File was not re-written or touched


def test_atomic_write_replace(tmp_path: Path):
    """Ensures writes use temporary files on the same volume and atomic rename."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    sample_content = b"Atomic Write Integrity Check"

    obj = vault.store_content_object(
        content=sample_content,
        jurisdiction="delhi",
        doc_type="order",
        year=2024,
        ext="pdf",
    )
    assert obj.vault_path.exists()
    # Ensure no leftover tmp files
    temp_files = list(obj.vault_path.parent.glob("*.tmp*"))
    assert len(temp_files) == 0


def test_path_traversal_protection(tmp_path: Path):
    """Rejects malicious jurisdiction or doc_type path segments (e.g. ../../etc)."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    with pytest.raises(ValueError, match="Path traversal detected"):
        vault.store_content_object(
            content=b"malicious",
            jurisdiction="../../etc",
            doc_type="judgment",
            year=2024,
            ext="pdf",
        )
    with pytest.raises(ValueError, match="Path traversal detected"):
        vault.store_content_object(
            content=b"malicious",
            jurisdiction="sci",
            doc_type="..\\evil",
            year=2024,
            ext="pdf",
        )


def test_retrieve_corrupted_file_raises(tmp_path: Path):
    """Retrieving a file whose SHA-256 does not match its filename raises an error."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    sample_content = b"Original uncorrupted bytes"
    obj = vault.store_content_object(
        content=sample_content,
        jurisdiction="sci",
        doc_type="judgment",
        year=2024,
        ext="pdf",
    )
    # Corrupt the file on disk
    with open(obj.vault_path, "wb") as f:
        f.write(b"Tampered corrupted bytes!")

    with pytest.raises(ValueError, match="Checksum mismatch"):
        vault.retrieve_content_object(obj.vault_path)
