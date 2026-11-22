"""DHARANEX Content-Addressed Raw Document Vault Manager.

Implements hybrid hierarchical content-addressed storage per D-05:
  data/vault/{jurisdiction}/{doc_type}/{year}/{sha256[:2]}/{sha256}.{ext}
Guarantees byte-level provenance (PROV-01, VAULT-01), Windows atomic writes,
content deduplication, and path traversal protection.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import tempfile
from typing import BinaryIO, Union


@dataclass(frozen=True)
class ContentObject:
    """Immutable representation of a content object in the filesystem vault."""

    sha256: str
    file_size_bytes: int
    mime_type: str
    vault_path: Path


def compute_sha256(data: Union[bytes, BinaryIO], chunk_size: int = 65536) -> str:
    """Compute SHA-256 hex digest using streaming chunk reads to maintain low RAM footprint."""
    hasher = hashlib.sha256()
    if isinstance(data, bytes):
        hasher.update(data)
    else:
        while chunk := data.read(chunk_size):
            hasher.update(chunk)
    return hasher.hexdigest().lower()


class VaultManager:
    """Manages content-addressed storage of raw legal document artifacts."""

    def __init__(self, base_dir: Union[Path, str] = "data/vault") -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _sanitize_segment(self, segment: str, name: str) -> str:
        """Ensure path segments do not contain traversal attempts or forbidden characters."""
        seg = str(segment).strip()
        if ".." in seg or "/" in seg or "\\" in seg or "\x00" in seg:
            raise ValueError(f"Path traversal detected in {name}: {segment}")
        cleaned = re.sub(r"[^a-zA-Z0-9_\-]", "_", seg).lower()
        if not cleaned:
            raise ValueError(f"Invalid empty or forbidden path segment for {name}")
        return cleaned

    def get_vault_path(
        self,
        jurisdiction: str,
        doc_type: str,
        year: int,
        sha256: str,
        ext: str = "bin",
    ) -> Path:
        """Compute the deterministic vault path for a content object per D-05."""
        j_clean = self._sanitize_segment(jurisdiction, "jurisdiction")
        d_clean = self._sanitize_segment(doc_type, "doc_type")
        ext_clean = self._sanitize_segment(ext.lstrip("."), "extension")
        sha_clean = self._sanitize_segment(sha256.lower(), "sha256")

        prefix = sha_clean[:2]
        return self.base_dir / j_clean / d_clean / str(year) / prefix / f"{sha_clean}.{ext_clean}"

    def store_content_object(
        self,
        content: Union[bytes, BinaryIO],
        jurisdiction: str,
        doc_type: str,
        year: int,
        ext: str = "bin",
        mime_type: str = "application/octet-stream",
    ) -> ContentObject:
        """Store raw document content into the content-addressed vault with Windows atomic writes.

        Performs deduplication by SHA-256: if the file already exists with identical hash,
        the existing ContentObject is returned without re-writing.
        """
        if isinstance(content, bytes):
            data_bytes = content
            sha256_hash = compute_sha256(data_bytes)
            size_bytes = len(data_bytes)
        else:
            # Read all into memory if stream, or compute hash
            data_bytes = content.read()
            sha256_hash = compute_sha256(data_bytes)
            size_bytes = len(data_bytes)

        target_path = self.get_vault_path(
            jurisdiction=jurisdiction,
            doc_type=doc_type,
            year=year,
            sha256=sha256_hash,
            ext=ext,
        )

        target_dir = target_path.parent
        target_dir.mkdir(parents=True, exist_ok=True)

        # Deduplication check: if file already exists with valid size, do not overwrite
        if target_path.exists() and target_path.stat().st_size == size_bytes:
            return ContentObject(
                sha256=sha256_hash,
                file_size_bytes=size_bytes,
                mime_type=mime_type,
                vault_path=target_path,
            )

        # Atomic write pattern for Windows: write to temp file on same volume, then replace
        temp_file = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=target_dir,
                prefix="tmp_vault_",
                delete=False,
            ) as tf:
                temp_file = Path(tf.name)
                tf.write(data_bytes)
                tf.flush()
                os.fsync(tf.fileno())

            # Atomic replace
            os.replace(temp_file, target_path)
            temp_file = None
        finally:
            if temp_file and temp_file.exists():
                try:
                    temp_file.unlink()
                except OSError:
                    pass

        return ContentObject(
            sha256=sha256_hash,
            file_size_bytes=size_bytes,
            mime_type=mime_type,
            vault_path=target_path,
        )

    def retrieve_content_object(self, path: Path) -> bytes:
        """Retrieve binary content from vault with immediate SHA-256 integrity verification."""
        p = Path(path).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"Vault content file not found: {path}")

        # Extract expected hash from filename stem
        expected_sha = p.stem.lower()

        with open(p, "rb") as f:
            data = f.read()

        actual_sha = compute_sha256(data)
        if actual_sha != expected_sha:
            raise ValueError(
                f"Checksum mismatch for {p.name}: expected {expected_sha}, got {actual_sha}"
            )

        return data
