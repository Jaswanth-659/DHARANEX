"""DHARANEX Paragraph & Statutory Segmentation Engine.

Segments judicial decisions into numbered paragraphs with headings and
verbatim blockquotes, and segments statutory texts into sections, sub-sections,
and amendment footnotes with Phase 1 two-tier URN fragments per SCHEMA-02.
"""

from __future__ import annotations

import re
from typing import List, Optional

from dharanex.schemas.documents import (
    AmendmentFootnote,
    ParagraphSegment,
    StatuteSection,
    SubSectionNode,
)

# Match paragraph starts like "1. ", "[1] ", "12. " at start of line
_RE_PARA_START = re.compile(r"^\s*(?:\[(\d+)\]|(\d+)\.)\s+(.*)$")
# Match section headings like "I. BACKGROUND", "BACKGROUND", "A. Facts"
_RE_HEADING = re.compile(
    r"^\s*(?:[IVXLCDM]+\.|[A-Z]\.)\s+[A-Z][A-Za-z0-9\s,\-]+$|^\s*[A-Z][A-Z\s]{3,40}$"
)
# Match verbatim quotes enclosed in double quotes across lines
_RE_QUOTED_BLOCK = re.compile(r'"([^"]{20,})"')

# Match statutory section headers like "Section 34. Title" or "34. Title.—"
_RE_SECTION_HEADER = re.compile(
    r"^\s*(?:Section\s+)?(\d+[A-Z]?)\.\s+(.+)$", re.IGNORECASE
)
# Match sub-sections like "(1) ...", "(2) ..." or clauses "(a) ..."
_RE_SUBSECTION = re.compile(r"^\s*\(([0-9a-zA-Z]+)\)\s+(.*)$")
# Match legislative amendment footnotes like "[Subs. by Act 3 of 2016, s. 18]"
_RE_AMEND_FOOTNOTE = re.compile(
    r"\[(Subs\.|Ins\.|Omitted|Repealed|Amended)\s+by\s+([^\]]+)\]",
    re.IGNORECASE,
)


def _extract_quotes(text: str) -> List[str]:
    return [m.group(1).strip() for m in _RE_QUOTED_BLOCK.finditer(text)]


def segment_judgment_paragraphs(
    raw_text: str,
    container_urn: Optional[str] = None,
) -> List[ParagraphSegment]:
    """Segment judgment text into ParagraphSegment objects with #pN fragments."""
    lines = raw_text.splitlines()
    segments: List[ParagraphSegment] = []

    current_heading: Optional[str] = None
    current_para_num: Optional[int] = None
    current_lines: List[str] = []

    def _flush() -> None:
        nonlocal current_para_num, current_lines, current_heading
        if current_para_num is None:
            return
        body = "\n".join(current_lines).strip()
        frag = f"p{current_para_num}"
        full_urn = f"{container_urn}#{frag}" if container_urn else None
        segments.append(
            ParagraphSegment(
                paragraph_number=current_para_num,
                fragment_id=frag,
                full_urn=full_urn,
                heading=current_heading,
                text=body,
                quoted_blocks=_extract_quotes(body),
            )
        )
        current_para_num = None
        current_lines = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current_lines:
                current_lines.append("")
            continue

        m_para = _RE_PARA_START.match(line)
        if m_para:
            _flush()
            num_str = m_para.group(1) or m_para.group(2)
            current_para_num = int(num_str)
            current_lines = [stripped]
            continue

        if current_para_num is None and _RE_HEADING.match(stripped):
            current_heading = stripped
            continue

        # Check if a new heading appears between paragraphs
        if _RE_HEADING.match(stripped) and (not current_lines or current_lines[-1] == ""):
            _flush()
            current_heading = stripped
            continue

        if current_para_num is not None:
            current_lines.append(stripped)

    _flush()

    # Fallback: if no numbered paragraphs found, emit single paragraph #p1
    if not segments and raw_text.strip():
        body = raw_text.strip()
        full_urn = f"{container_urn}#p1" if container_urn else None
        segments.append(
            ParagraphSegment(
                paragraph_number=1,
                fragment_id="p1",
                full_urn=full_urn,
                heading=current_heading,
                text=body,
                quoted_blocks=_extract_quotes(body),
            )
        )

    return segments


def _extract_footnotes(text: str) -> List[AmendmentFootnote]:
    notes: List[AmendmentFootnote] = []
    for m in _RE_AMEND_FOOTNOTE.finditer(text):
        op_raw = m.group(1).upper().rstrip(".")
        op_map = {
            "SUBS": "SUBS",
            "INS": "INS",
            "OMITTED": "OMIT",
            "REPEALED": "REPEAL",
            "AMENDED": "AMEND",
        }
        notes.append(
            AmendmentFootnote(
                operation=op_map.get(op_raw, "UNKNOWN"),
                amending_act_ref=m.group(2).strip(),
                raw_text=m.group(0),
            )
        )
    return notes


def segment_statute_sections(
    raw_text: str,
    act_urn: Optional[str] = None,
) -> List[StatuteSection]:
    """Segment legislative text into StatuteSection nodes with #sN and #cl_id fragments."""
    lines = raw_text.splitlines()
    sections: List[StatuteSection] = []

    cur_sec_num: Optional[str] = None
    cur_title: Optional[str] = None
    cur_lines: List[str] = []

    def _flush() -> None:
        nonlocal cur_sec_num, cur_title, cur_lines
        if cur_sec_num is None:
            return
        body = "\n".join(cur_lines).strip()
        frag = f"s{cur_sec_num}"
        sec_urn = f"{act_urn}:{frag}" if act_urn else None

        sub_nodes: List[SubSectionNode] = []
        for s_line in cur_lines:
            m_sub = _RE_SUBSECTION.match(s_line)
            if m_sub:
                lbl = m_sub.group(1)
                cl_frag = f"cl_{lbl.lower()}"
                cl_urn = f"{sec_urn}#{cl_frag}" if sec_urn else None
                sub_nodes.append(
                    SubSectionNode(
                        label=f"({lbl})",
                        fragment_id=cl_frag,
                        full_urn=cl_urn,
                        text=s_line.strip(),
                    )
                )

        sections.append(
            StatuteSection(
                section_number=cur_sec_num,
                title=cur_title,
                fragment_id=frag,
                full_urn=sec_urn,
                text=body,
                sub_sections=sub_nodes,
                amendment_footnotes=_extract_footnotes(body),
            )
        )
        cur_sec_num = None
        cur_title = None
        cur_lines = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        m_sec = _RE_SECTION_HEADER.match(stripped)
        if m_sec:
            _flush()
            cur_sec_num = m_sec.group(1)
            cur_title = m_sec.group(2).strip()
            cur_lines = [stripped]
        elif cur_sec_num is not None:
            cur_lines.append(stripped)

    _flush()
    return sections
