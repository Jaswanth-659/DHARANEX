"""DHARANEX Canonical Document Models.

Strictly separates:
1. RawSourceRef (cryptographic vault SHA-256 + acquisition metadata)
2. ExtractedJudgment / ExtractedStatute (structured extracted text & metadata)
3. VerifiedRelationshipRef (verified citations/treatments/amendments)
per SCHEMA-01, SCHEMA-02, and D3-01.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from dharanex.core.provenance import SourceTier


class ExtractionMethod(str, Enum):
    DIGITAL_PDF = "DIGITAL_PDF"
    OCR_TESSERACT = "OCR_TESSERACT"
    HTML_DSPACE = "HTML_DSPACE"
    MANUAL_TEXT = "MANUAL_TEXT"


class RelationshipVerificationStatus(str, Enum):
    UNVERIFIED = "UNVERIFIED"
    RULE_MATCHED = "RULE_MATCHED"
    EDITORIALLY_CONFIRMED = "EDITORIALLY_CONFIRMED"


class RawSourceRef(BaseModel):
    """Layer 1: Immutable cryptographic provenance reference to vault payload."""

    model_config = ConfigDict(frozen=True)

    sha256: str
    acquisition_id: str
    canonical_urn: str
    source_tier: SourceTier
    mime_type: str = "application/pdf"


class ParagraphSegment(BaseModel):
    """Paragraph-level segment with Phase 1 two-tier URN fragment (#pN) per SCHEMA-02."""

    model_config = ConfigDict(frozen=True)

    paragraph_number: int
    fragment_id: str
    full_urn: Optional[str] = None
    heading: Optional[str] = None
    text: str
    quoted_blocks: List[str] = Field(default_factory=list)
    cited_references: List[str] = Field(default_factory=list)


class ExtractedJudgment(BaseModel):
    """Layer 2: Extracted structured content of a judicial decision (unverified by default)."""

    model_config = ConfigDict(frozen=True)

    case_title: Optional[str] = None
    court: Optional[str] = None
    decision_date: Optional[str] = None
    coram: List[str] = Field(default_factory=list)
    counsel: List[str] = Field(default_factory=list)
    case_numbers: List[str] = Field(default_factory=list)
    neutral_citations: List[str] = Field(default_factory=list)
    cited_statutes: List[str] = Field(default_factory=list)
    extraction_method: ExtractionMethod
    ocr_languages_used: List[str] = Field(default_factory=list)
    extraction_warnings: List[str] = Field(default_factory=list)
    paragraphs: List[ParagraphSegment] = Field(default_factory=list)
    raw_full_text: str = ""
    extracted_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class AmendmentFootnote(BaseModel):
    """Legislative amendment footnote extracted from statutory text."""

    model_config = ConfigDict(frozen=True)

    operation: str  # e.g., SUBS, INS, OMIT, REPEAL, UNKNOWN
    amending_act_ref: Optional[str] = None
    raw_text: str


class SubSectionNode(BaseModel):
    """Sub-section or clause within a statutory section with #cl_id fragment."""

    model_config = ConfigDict(frozen=True)

    label: str
    fragment_id: str
    full_urn: Optional[str] = None
    text: str


class StatuteSection(BaseModel):
    """Statutory section node with #sN fragment, sub-sections, and amendment footnotes."""

    model_config = ConfigDict(frozen=True)

    section_number: str
    title: Optional[str] = None
    fragment_id: str
    full_urn: Optional[str] = None
    text: str
    sub_sections: List[SubSectionNode] = Field(default_factory=list)
    amendment_footnotes: List[AmendmentFootnote] = Field(default_factory=list)


class StatuteSchedule(BaseModel):
    """Schedule attached to a statute."""

    model_config = ConfigDict(frozen=True)

    schedule_number: str
    title: Optional[str] = None
    text: str


class ExtractedStatute(BaseModel):
    """Layer 2: Extracted structured content of a legislative Act/Statute."""

    model_config = ConfigDict(frozen=True)

    act_title: Optional[str] = None
    act_number: Optional[str] = None
    year: Optional[int] = None
    statement_of_objects: Optional[str] = None
    sections: List[StatuteSection] = Field(default_factory=list)
    schedules: List[StatuteSchedule] = Field(default_factory=list)
    extraction_method: ExtractionMethod
    extraction_warnings: List[str] = Field(default_factory=list)
    raw_full_text: str = ""
    extracted_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class VerifiedRelationshipRef(BaseModel):
    """Layer 3: Explicitly separated legal relationship edge."""

    model_config = ConfigDict(frozen=True)

    source_urn: str
    target_urn: str
    relation_type: str  # CITES, INTERPRETS, AMENDS, REPEALS, etc.
    source_fragment: Optional[str] = None
    verification_status: RelationshipVerificationStatus = (
        RelationshipVerificationStatus.UNVERIFIED
    )
    evidence_snippet: Optional[str] = None


class CanonicalJudgmentRecord(BaseModel):
    """Composite container keeping raw provenance, extracted content, and relationships strictly separated."""

    model_config = ConfigDict(frozen=True)

    raw: RawSourceRef
    extracted: ExtractedJudgment
    relationships: List[VerifiedRelationshipRef] = Field(default_factory=list)


class CanonicalStatuteRecord(BaseModel):
    """Composite container for a canonical statutory record."""

    model_config = ConfigDict(frozen=True)

    raw: RawSourceRef
    extracted: ExtractedStatute
    relationships: List[VerifiedRelationshipRef] = Field(default_factory=list)
