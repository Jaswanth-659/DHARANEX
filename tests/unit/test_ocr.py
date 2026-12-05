"""Unit tests for offline TesseractOcrEngine and scanned PDF fallback."""

import io
import pytest
from PIL import Image, ImageDraw

from dharanex.parsers.ocr import TesseractOcrEngine, find_tesseract_executable
from dharanex.parsers.pdf_judgment import PdfJudgmentExtractor
from dharanex.schemas.documents import ExtractionMethod
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def _build_scanned_image_pdf(text: str) -> bytes:
    """Create a real image-only (non-searchable) PDF containing rendered text."""
    img = Image.new("RGB", (900, 220), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((30, 60), text, fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PDF")
    return buf.getvalue()


def test_tesseract_binary_detection_and_language_routing():
    """Auto-detects Tesseract on Windows and gracefully falls back when 'hin' is missing."""
    exe = find_tesseract_executable()
    assert exe is not None, "Tesseract executable should be detected on this machine"

    engine = TesseractOcrEngine(tesseract_cmd=exe)
    langs = engine.get_available_languages()
    assert "eng" in langs

    selected, warnings = engine.resolve_languages(["eng", "hin"])
    assert "eng" in selected
    if "hin" not in langs:
        assert any("hin" in w for w in warnings)


def test_ocr_fallback_on_image_only_pdf(enforce_air_gap):  # noqa: F811
    """PdfJudgmentExtractor triggers TesseractOcrEngine when digital text < 50 chars/page."""
    scanned_pdf = _build_scanned_image_pdf("SUPREME COURT OF INDIA 2024 INSC 123")
    ocr_engine = TesseractOcrEngine()
    extractor = PdfJudgmentExtractor(ocr_engine=ocr_engine)

    extracted = extractor.extract_judgment(
        scanned_pdf,
        container_urn="dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1",
        ocr_languages=["eng", "hin"],
    )
    assert extracted.extraction_method == ExtractionMethod.OCR_TESSERACT
    assert "eng" in extracted.ocr_languages_used
    assert len(extracted.raw_full_text.strip()) > 0
