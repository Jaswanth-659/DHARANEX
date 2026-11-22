"""DHARANEX Reproducible Metadata Sidecar Engine.

Provides self-describing .meta.json sidecars stored alongside raw vault artifacts.
Sidecars are reproducible exports from SQLite (the sole canonical authority) per D-06.
Captures licensing and reuse terms per D-14 and digital signature evidence per D-11.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field


class DocumentSidecar(BaseModel):
    """Structured reproducible metadata export accompanying a vault content object."""

    model_config = ConfigDict(frozen=True)

    sha256: str
    file_size_bytes: int
    mime_type: str
    acquisition_timestamp: str
    source_url: str
    collector_version: str
    collection_method: str
    license_type: str
    license_terms_url: Optional[str] = None
    signature_status: str = Field(default="UNVERIFIED")
    signature_evidence: Optional[Dict[str, Any]] = None


def export_sidecar(target_path: Path, sidecar: DocumentSidecar) -> Path:
    """Export a DocumentSidecar to target_path (.meta.json) atomically."""
    p = Path(target_path).resolve()
    p.parent.mkdir(parents=True, exist_ok=True)

    payload = sidecar.model_dump_json(indent=2)
    temp_file = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=p.parent,
            prefix="tmp_meta_",
            suffix=".json",
            mode="w",
            encoding="utf-8",
            delete=False,
        ) as tf:
            temp_file = Path(tf.name)
            tf.write(payload)
            tf.flush()
            os.fsync(tf.fileno())

        os.replace(temp_file, p)
        temp_file = None
    finally:
        if temp_file and temp_file.exists():
            try:
                temp_file.unlink()
            except OSError:
                pass

    return p


def load_sidecar(sidecar_path: Path) -> DocumentSidecar:
    """Load and validate a .meta.json sidecar file."""
    p = Path(sidecar_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Sidecar file not found: {sidecar_path}")

    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)

    return DocumentSidecar.model_validate(data)
