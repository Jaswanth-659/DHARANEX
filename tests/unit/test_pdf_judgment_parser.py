"""Unit tests for offline PdfJudgmentExtractor using real generated digital PDF bytes."""

import pytest

from dharanex.parsers.pdf_judgment import PdfJudgmentExtractor
from dharanex.schemas.documents import ExtractionMethod
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def _build_minimal_pdf(lines: list[str]) -> bytes:
    """Create a valid, minimal searchable PDF 1.4 byte payload without external dependencies."""
    escaped_ops = []
    y = 750
    for line in lines:
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        escaped_ops.append(f"BT /F1 11 Tf 50 {y} Td ({safe}) Tj ET")
        y -= 16
    stream_data = "\n".join(escaped_ops).encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        b"4 0 obj << /Length " + str(len(stream_data)).encode("ascii") + b" >> stream\n" + stream_data + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf)


def test_pdf_judgment_extractor_parses_digital_pdf(enforce_air_gap):  # noqa: F811
    """Extracts text, coram, counsel, date, case numbers, citations, and paragraphs via pdfplumber offline."""
    pdf_bytes = _build_minimal_pdf([
        "IN THE SUPREME COURT OF INDIA",
        "2024 INSC 123",
        "Civil Appeal No. 1234 of 2020",
        "ABC Pvt. Ltd. v. Union of India",
        "CORAM: Justice A.K. Sharma, Justice R. Verma",
        "Counsel: Mr. X, Senior Advocate for Appellant; Mr. Y for Respondent",
        "Date of Judgment: 15-01-2024",
        "1. Leave granted. This appeal interprets Section 34 of the Arbitration and Conciliation Act, 1996.",
        "2. For the reasons recorded above, the appeal is allowed.",
    ])

    extractor = PdfJudgmentExtractor()
    assert extractor.can_parse("application/pdf", "judgment")

    extracted = extractor.extract_judgment(
        pdf_bytes,
        container_urn="dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1",
    )
    assert extracted.extraction_method == ExtractionMethod.DIGITAL_PDF
    assert extracted.court == "Supreme Court of India"
    assert "2024 INSC 123" in extracted.neutral_citations
    assert any("1234" in cn for cn in extracted.case_numbers)
    assert len(extracted.coram) >= 2
    assert any("Sharma" in j for j in extracted.coram)
    assert len(extracted.counsel) >= 1
    assert extracted.decision_date == "15-01-2024"
    assert any("Arbitration and Conciliation Act, 1996" in s for s in extracted.cited_statutes)
    assert len(extracted.paragraphs) == 2
    assert extracted.paragraphs[0].fragment_id == "p1"
