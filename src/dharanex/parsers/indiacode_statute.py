"""DHARANEX Offline India Code Legislative Parser.

Extracts acts, act numbers/years, statements of objects and reasons, sections,
sub-sections, schedules, and amendment footnotes from India Code HTML and
digital PDFs completely offline per PARSE-02 and AIR-01.
"""

from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup
import pdfplumber

from dharanex.parsers.base import BaseParser, ParsedDocumentStub
from dharanex.parsers.segmenter import segment_statute_sections
from dharanex.schemas.documents import (
    ExtractionMethod,
    ExtractedStatute,
    StatuteSchedule,
)

_RE_ACT_NO_YEAR = re.compile(r"Act\s+No\.?\s*(\d+)\s+of\s+(\d{4})", re.IGNORECASE)
_RE_SCHEDULE = re.compile(
    r"((?:THE\s+)?(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|\d+(?:ST|ND|RD|TH)?)\s+SCHEDULE)\s*(.*)",
    re.IGNORECASE,
)


class IndiaCodeStatuteParser(BaseParser):
    """Offline legislative parser for India Code HTML and PDF statutes."""

    def can_parse(self, mime_type: str, doc_type: str) -> bool:
        return mime_type.lower() in {"text/html", "application/pdf"} and doc_type.lower() in {
            "act",
            "statute",
            "legislation",
        }

    def _extract_schedules(self, text: str) -> List[StatuteSchedule]:
        schedules: List[StatuteSchedule] = []
        lines = text.splitlines()
        cur_num: Optional[str] = None
        cur_lines: List[str] = []

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            m = _RE_SCHEDULE.match(stripped)
            if m:
                if cur_num is not None:
                    schedules.append(
                        StatuteSchedule(
                            schedule_number=cur_num,
                            text="\n".join(cur_lines).strip(),
                        )
                    )
                cur_num = m.group(1).strip().upper()
                cur_lines = [stripped]
            elif cur_num is not None:
                cur_lines.append(stripped)

        if cur_num is not None:
            schedules.append(
                StatuteSchedule(
                    schedule_number=cur_num,
                    text="\n".join(cur_lines).strip(),
                )
            )
        return schedules

    def extract_statute(
        self,
        content: bytes,
        mime_type: str = "text/html",
        act_urn: Optional[str] = None,
    ) -> ExtractedStatute:
        """Extract structured ExtractedStatute from HTML or PDF bytes."""
        act_title: Optional[str] = None
        statement_of_objects: Optional[str] = None

        if mime_type.lower() == "text/html":
            soup = BeautifulSoup(content.decode("utf-8", errors="replace"), "html.parser")
            title_el = soup.find("h1") or soup.find("title")
            if title_el:
                act_title = title_el.get_text(strip=True)

            sor_div = soup.find(id=re.compile(r"statement[-_]?of[-_]?objects", re.IGNORECASE))
            if sor_div:
                # Exclude the heading text if present
                paragraphs = [p.get_text(" ", strip=True) for p in sor_div.find_all("p")]
                statement_of_objects = "\n".join(paragraphs) if paragraphs else sor_div.get_text(" ", strip=True)

            full_text = soup.get_text("\n", strip=True)
            method = ExtractionMethod.HTML_DSPACE
        else:
            pages: List[str] = []
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                for page in pdf.pages:
                    pages.append(page.extract_text() or "")
            full_text = "\n".join(pages)
            method = ExtractionMethod.DIGITAL_PDF
            first_lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]
            if first_lines:
                act_title = first_lines[0]

        act_number: Optional[str] = None
        year: Optional[int] = None
        if m_meta := _RE_ACT_NO_YEAR.search(full_text):
            act_number = m_meta.group(1)
            year = int(m_meta.group(2))

        sections = segment_statute_sections(full_text, act_urn=act_urn)
        schedules = self._extract_schedules(full_text)

        return ExtractedStatute(
            act_title=act_title,
            act_number=act_number,
            year=year,
            statement_of_objects=statement_of_objects,
            sections=sections,
            schedules=schedules,
            extraction_method=method,
            raw_full_text=full_text,
        )

    def parse(self, content: bytes, metadata: Dict[str, Any]) -> ParsedDocumentStub:
        extracted = self.extract_statute(
            content,
            mime_type=metadata.get("mime_type", "text/html"),
            act_urn=metadata.get("canonical_urn"),
        )
        return ParsedDocumentStub(
            raw_text_preview=extracted.raw_full_text[:200],
            char_count=len(extracted.raw_full_text),
            metadata={"extracted_statute": extracted.model_dump()},
        )
