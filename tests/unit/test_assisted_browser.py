"""Unit tests for user-assisted browser acquisition validation and atomic staging."""

import json
from pathlib import Path
import pytest

from dharanex.collectors.assisted_browser import (
    save_validated_pdf_atomically,
    update_corpus_manifest,
    validate_pdf_bytes,
)
from tests.unit.test_pdf_judgment_parser import _build_minimal_pdf


def test_validate_pdf_bytes_rejects_html_or_invalid():
    with pytest.raises(ValueError, match="missing %PDF-"):
        validate_pdf_bytes(b"<html><body>Not a PDF</body></html>")
    with pytest.raises(ValueError, match="unexpectedly small"):
        validate_pdf_bytes(b"%PDF-1.4\ntiny")


def test_save_validated_pdf_atomically_and_manifest(tmp_path: Path):
    # Pad PDF to > 1024 bytes so it passes non-trivial size check
    pdf_bytes = _build_minimal_pdf([
        "IN THE SUPREME COURT OF INDIA",
        "2024 INSC 123",
        "Arbitration and Conciliation Act, 1996",
        " ".join(["Legal text padding"] * 60),
    ])
    target = tmp_path / "legal_corpus" / "sci_judgment.pdf"
    res = save_validated_pdf_atomically(
        raw_bytes=pdf_bytes,
        target_path=target,
        source_url="https://scr.sci.gov.in/test.pdf",
        required_keywords=("supreme court",),
    )
    assert target.is_file()
    assert res.file_size_bytes == len(pdf_bytes)
    assert len(res.sha256) == 64

    manifest_path = tmp_path / "legal_corpus" / "corpus_manifest.json"
    update_corpus_manifest(manifest_path, "sci_judgment", res)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data["sci_judgment"]["sha256"] == res.sha256
    assert data["sci_judgment"]["collection_method"] == "HUMAN_ASSISTED_BROWSER"
