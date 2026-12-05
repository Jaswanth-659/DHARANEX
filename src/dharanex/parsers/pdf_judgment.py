"""DHARANEX Offline Digital PDF Judgment Extractor.

Uses pdfplumber (with pypdf fallback) to extract text, coram, counsel,
decision date, case numbers, neutral citations, cited statutes, and
segmented paragraphs completely offline per PARSE-01 and AIR-01.
Automatically delegates to an optional OcrEngine when digital text is sparse (< 50 chars/page).
"""

from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional, Protocol

import pdfplumber
from pypdf import PdfReader

from dharanex.core.citation import CitationType, normalize_citation
from dharanex.parsers.base import BaseParser, ParsedDocumentStub
from dharanex.parsers.segmenter import segment_judgment_paragraphs
from dharanex.schemas.documents import ExtractionMethod, ExtractedJudgment


class OcrEngineProtocol(Protocol):
    """Protocol for offline OCR fallback engines."""

    def extract_text_from_pdf(self, pdf_bytes: bytes, languages: Optional[List[str]] = None) -> tuple[str, List[str], List[str]]:
        """Return (extracted_text, languages_used, warnings)."""
        ...


_RE_CORAM = re.compile(r"(?:CORAM|BENCH)\s*[:\-]\s*(.+)", re.IGNORECASE)
_RE_COUNSEL = re.compile(r"(?:COUNSEL|APPEARANCES?)\s*[:\-]\s*(.+)", re.IGNORECASE)
_RE_DATE = re.compile(
    r"(?:Date\s+of\s+(?:Judgment|Decision|Order)|Decided\s+on|Pronounced\s+on)\s*[:\-]\s*([0-9]{1,2}[\-/\.][0-9]{1,2}[\-/\.][0-9]{2,4}|[A-Za-z]+\s+\d{1,2},?\s+\d{4})",
    re.IGNORECASE,
)
_RE_CASE_NUM = re.compile(
    r"((?:Civil|Criminal)\s+Appeal\s+No\.?\s*\d+\s+of\s+\d{4}|Writ\s+Petition\s*\([^)]+\)\s*No\.?\s*\d+\s+of\s+\d{4}|S\.?L\.?P\.?\s*\([^)]+\)\s*No\.?\s*\d+\s+of\s+\d{4})",
    re.IGNORECASE,
)
_RE_NEUTRAL_INSC = re.compile(r"\b(\d{4}\s+INSC\s+\d+)\b", re.IGNORECASE)
_RE_NEUTRAL_HC = re.compile(r"\b(\d{4}:[A-Za-z0-9\-]+:\d+)\b")
_RE_STATUTE_REF = re.compile(
    r"((?:[A-Z][A-Za-z&\-\s]+)\s+Act,\s+\d{4}|Constitution\s+of\s+India)",
)


class PdfJudgmentExtractor(BaseParser):
    """Extracts structured judgment metadata and paragraphs from PDF bytes offline."""

    MIN_CHARS_PER_PAGE_DIGITAL = 50

    def __init__(self, ocr_engine: Optional[OcrEngineProtocol] = None) -> None:
        self.ocr_engine = ocr_engine

    def can_parse(self, mime_type: str, doc_type: str) -> bool:
        return mime_type.lower() == "application/pdf" and doc_type.lower() in {
            "judgment",
            "order",
            "decision",
        }

    def _extract_digital_text(self, pdf_bytes: bytes) -> tuple[str, int]:
        """Extract text using pdfplumber, falling back to pypdf if needed."""
        pages_text: List[str] = []
        try:
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                for page in pdf.pages:
                    pages_text.append(page.extract_text() or "")
        except Exception:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            for page in reader.pages:
                pages_text.append(page.extract_text() or "")

        page_count = max(len(pages_text), 1)
        return "\n".join(pages_text), page_count

    def extract_judgment(
        self,
        pdf_bytes: bytes,
        container_urn: Optional[str] = None,
        ocr_languages: Optional[List[str]] = None,
    ) -> ExtractedJudgment:
        """Extract structured ExtractedJudgment from PDF bytes."""
        full_text, page_count = self._extract_digital_text(pdf_bytes)
        non_ws_chars = len(re.sub(r"\s+", "", full_text))
        avg_chars = non_ws_chars / page_count

        extraction_method = ExtractionMethod.DIGITAL_PDF
        ocr_langs_used: List[str] = []
        warnings: List[str] = []

        if avg_chars < self.MIN_CHARS_PER_PAGE_DIGITAL:
            if self.ocr_engine is not None:
                ocr_text, ocr_langs_used, ocr_warnings = self.ocr_engine.extract_text_from_pdf(
                    pdf_bytes, languages=ocr_languages
                )
                warnings.extend(ocr_warnings)
                if ocr_text.strip():
                    full_text = ocr_text
                    extraction_method = ExtractionMethod.OCR_TESSERACT
                else:
                    warnings.append("OCR fallback yielded empty text")
            else:
                warnings.append(
                    f"Sparse digital text ({avg_chars:.1f} chars/page < {self.MIN_CHARS_PER_PAGE_DIGITAL}); no OCR engine configured"
                )

        # Metadata extraction
        court: Optional[str] = None
        if "SUPREME COURT OF INDIA" in full_text.upper():
            court = "Supreme Court of India"
        elif m_hc := re.search(r"HIGH COURT OF ([A-Z\s&]+)", full_text, re.IGNORECASE):
            court = f"High Court of {m_hc.group(1).strip().title()}"

        coram: List[str] = []
        for m in _RE_CORAM.finditer(full_text):
            parts = [p.strip() for p in re.split(r"[,;&]", m.group(1)) if p.strip()]
            coram.extend(parts)

        counsel: List[str] = []
        for m in _RE_COUNSEL.finditer(full_text):
            parts = [p.strip() for p in m.group(1).split(";") if p.strip()]
            counsel.extend(parts)

        decision_date: Optional[str] = None
        if m_date := _RE_DATE.search(full_text):
            decision_date = m_date.group(1).strip()

        case_numbers = list(dict.fromkeys(m.group(1).strip() for m in _RE_CASE_NUM.finditer(full_text)))

        neutral_citations: List[str] = []
        for pat in (_RE_NEUTRAL_INSC, _RE_NEUTRAL_HC):
            for m in pat.finditer(full_text):
                norm = normalize_citation(m.group(1))
                if norm.citation_type in (CitationType.NEUTRAL_SCI, CitationType.NEUTRAL_HC):
                    if norm.citation_normalized not in neutral_citations:
                        neutral_citations.append(norm.citation_normalized)

        cited_statutes = list(
            dict.fromkeys(
                re.sub(r"^(?:of|the|under)\s+", "", m.group(1).strip(), flags=re.IGNORECASE)
                for m in _RE_STATUTE_REF.finditer(full_text)
            )
        )

        # Infer case title (first "X v. Y" or "X vs. Y" line)
        case_title: Optional[str] = None
        for line in full_text.splitlines()[:25]:
            if re.search(r"\b(?:v\.|vs\.?)\b", line, re.IGNORECASE):
                case_title = line.strip()
                break

        paragraphs = segment_judgment_paragraphs(full_text, container_urn=container_urn)

        return ExtractedJudgment(
            case_title=case_title,
            court=court,
            decision_date=decision_date,
            coram=coram,
            counsel=counsel,
            case_numbers=case_numbers,
            neutral_citations=neutral_citations,
            cited_statutes=cited_statutes,
            extraction_method=extraction_method,
            ocr_languages_used=ocr_langs_used,
            extraction_warnings=warnings,
            paragraphs=paragraphs,
            raw_full_text=full_text,
        )

    def parse(self, content: bytes, metadata: Dict[str, Any]) -> ParsedDocumentStub:
        extracted = self.extract_judgment(
            content,
            container_urn=metadata.get("canonical_urn"),
        )
        return ParsedDocumentStub(
            raw_text_preview=extracted.raw_full_text[:200],
            char_count=len(extracted.raw_full_text),
            metadata={"extracted_judgment": extracted.model_dump()},
        )
