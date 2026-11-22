"""DHARANEX Indian Legal Citation Normalizer & Aliasing Engine.

Decouples external citation formats (Neutral Citation, CNR, AIR, SCC, SCR)
from internal canonical identities. Enforces scoped uniqueness and preserves
raw original citation strings alongside normalized representations per D-02 and D-04.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
import re
from typing import Optional, Tuple
import uuid
from pydantic import BaseModel, ConfigDict, Field


class CitationType(str, Enum):
    """Classification of external legal citations and identifiers."""

    NEUTRAL_SCI = "NEUTRAL_SCI"
    NEUTRAL_HC = "NEUTRAL_HC"
    CNR = "CNR"
    REPORTER_AIR = "REPORTER_AIR"
    REPORTER_SCC = "REPORTER_SCC"
    REPORTER_SCR = "REPORTER_SCR"
    CASE_NUMBER = "CASE_NUMBER"
    UNKNOWN = "UNKNOWN"


class QuarantineReason(str, Enum):
    """Reason codes for ambiguous, unassigned, or conflicting citation records."""

    UNPARSEABLE_FORMAT = "UNPARSEABLE_FORMAT"
    AMBIGUOUS_MATCH = "AMBIGUOUS_MATCH"
    COLLIDING_CITATIONS = "COLLIDING_CITATIONS"
    MISSING_GROUNDING_KEY = "MISSING_GROUNDING_KEY"


class NormalizedCitation(BaseModel):
    """Result of normalizing an external citation string."""

    model_config = ConfigDict(frozen=True)

    citation_raw: str
    citation_normalized: str
    citation_type: CitationType
    jurisdiction: Optional[str] = None
    year: Optional[int] = None


class CitationAlias(BaseModel):
    """Citation alias mapping external reporter/court citation to canonical decision.

    Per D-02, uniqueness is scoped to (jurisdiction, citation_type, citation_normalized, decision_id).
    """

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    decision_id: str
    jurisdiction: str
    citation_type: CitationType
    citation_raw: str
    citation_normalized: str
    is_primary_external_id: bool = False
    source_attribution: Optional[str] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    @property
    def scoped_key(self) -> Tuple[str, str, str, str]:
        """Scoped uniqueness tuple per D-02."""
        return (
            self.jurisdiction.lower(),
            str(self.citation_type),
            self.citation_normalized.upper(),
            self.decision_id,
        )


class CaseCompositeKey(BaseModel):
    """Grounding evidence tuple (court, case_type, case_number, year) per D-04.

    Serves as grounding evidence, not a guaranteed unique judgment ID.
    """

    model_config = ConfigDict(frozen=True)

    court: str
    case_type: str
    case_number: str
    year: int

    @property
    def slug(self) -> str:
        """Normalized slug for internal decision key generation."""
        c = self.court.lower()
        if "supreme court" in c or c == "sci":
            c_prefix = "sci"
        elif "delhi" in c or c == "dhc":
            c_prefix = "delhi"
        elif "bombay" in c or c == "bhc":
            c_prefix = "bombay"
        else:
            c_prefix = re.sub(r"[^a-z0-9]", "_", c).strip("_")

        # Normalize case type (e.g. Civil Appeal -> ca, Writ Petition (Civil) -> wp_c)
        ct = self.case_type.lower()
        if "civil appeal" in ct:
            ct_slug = "ca"
        elif "criminal appeal" in ct:
            ct_slug = "crl_a"
        elif "special leave petition" in ct:
            ct_slug = "slp"
        elif "writ petition" in ct:
            ct_slug = "wp"
        else:
            ct_slug = re.sub(r"[^a-z0-9]", "_", ct).strip("_")

        num_clean = re.sub(r"[^a-z0-9]", "_", self.case_number.lower()).strip("_")
        return f"{c_prefix}:{ct_slug}_{num_clean}_{self.year}"


class QuarantineRecord(BaseModel):
    """Record of an ambiguous, unresolvable, or colliding citation routed to quarantine per D-04."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    raw_input: str
    reason_code: QuarantineReason
    detected_conflict: Optional[str] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


# Regular expression patterns for common Indian legal citation formats
_RE_SCI_NEUTRAL = re.compile(r"^\s*(\d{4})\s+INSC\s+(\d+)\s*$", re.IGNORECASE)
_RE_HC_NEUTRAL = re.compile(
    r"^\s*(\d{4}):([A-Za-z0-9\-]+):(\d+)\s*$", re.IGNORECASE
)
_RE_SCC = re.compile(
    r"^\s*\(?(\d{4})\)?\s+(\d+)\s+S\.?\s*C\.?\s*C\.?\s+(\d+)\s*$", re.IGNORECASE
)
_RE_AIR = re.compile(
    r"^\s*AIR\s+(\d{4})\s+([A-Za-z]+)\s+(\d+)\s*$", re.IGNORECASE
)
_RE_SCR = re.compile(
    r"^\s*\[?(\d{4})\]?\s+(\d+)\s+S\.?\s*C\.?\s*R\.?\s+(\d+)\s*$", re.IGNORECASE
)


def normalize_citation(raw_citation: str) -> NormalizedCitation:
    """Normalize Indian legal citations while preserving original raw string.

    Supports:
    - Supreme Court Neutral Citation (e.g., '2024 INSC 123')
    - High Court Neutral Citation (e.g., '2024:DHC:1234')
    - e-Courts 16-character CNR number (e.g., 'DLHC010000012024')
    - Law Reporters: SCC, AIR, SCR
    """
    raw = raw_citation

    # 1. Supreme Court Neutral Citation
    m_sci = _RE_SCI_NEUTRAL.match(raw)
    if m_sci:
        year = int(m_sci.group(1))
        num = int(m_sci.group(2))
        return NormalizedCitation(
            citation_raw=raw,
            citation_normalized=f"{year} INSC {num}",
            citation_type=CitationType.NEUTRAL_SCI,
            jurisdiction="sci",
            year=year,
        )

    # 2. High Court Neutral Citation
    m_hc = _RE_HC_NEUTRAL.match(raw)
    if m_hc:
        year = int(m_hc.group(1))
        bench = m_hc.group(2).upper()
        num = int(m_hc.group(3))
        # Map bench to jurisdiction slug
        j_map = {
            "DHC": "delhi",
            "BHC": "bombay",
            "BHC-OS": "bombay",
            "BHC-AS": "bombay",
            "MHC": "madras",
            "CAL": "calcutta",
            "AHC": "allahabad",
            "KHC": "karnataka",
        }
        jurisdiction = j_map.get(bench, bench.lower())
        return NormalizedCitation(
            citation_raw=raw,
            citation_normalized=f"{year}:{bench}:{num}",
            citation_type=CitationType.NEUTRAL_HC,
            jurisdiction=jurisdiction,
            year=year,
        )

    # 3. e-Courts CNR (16 alphanumeric characters, e.g. DLHC010000012024)
    # Strip spaces and hyphens
    stripped_cnr = re.sub(r"[\s\-]", "", raw).upper()
    if len(stripped_cnr) == 16 and stripped_cnr.isalnum():
        return NormalizedCitation(
            citation_raw=raw,
            citation_normalized=stripped_cnr,
            citation_type=CitationType.CNR,
            jurisdiction=None,
            year=None,
        )

    # 4. Supreme Court Cases (SCC)
    m_scc = _RE_SCC.match(raw)
    if m_scc:
        year = int(m_scc.group(1))
        vol = int(m_scc.group(2))
        page = int(m_scc.group(3))
        return NormalizedCitation(
            citation_raw=raw,
            citation_normalized=f"({year}) {vol} SCC {page}",
            citation_type=CitationType.REPORTER_SCC,
            jurisdiction="sci",
            year=year,
        )

    # 5. All India Reporter (AIR)
    m_air = _RE_AIR.match(raw)
    if m_air:
        year = int(m_air.group(1))
        court = m_air.group(2).upper()
        page = int(m_air.group(3))
        return NormalizedCitation(
            citation_raw=raw,
            citation_normalized=f"AIR {year} {court} {page}",
            citation_type=CitationType.REPORTER_AIR,
            jurisdiction=court.lower(),
            year=year,
        )

    # 6. Supreme Court Reports (SCR)
    m_scr = _RE_SCR.match(raw)
    if m_scr:
        year = int(m_scr.group(1))
        vol = int(m_scr.group(2))
        page = int(m_scr.group(3))
        return NormalizedCitation(
            citation_raw=raw,
            citation_normalized=f"[{year}] {vol} SCR {page}",
            citation_type=CitationType.REPORTER_SCR,
            jurisdiction="sci",
            year=year,
        )

    # Fallback: clean normalized representation
    normalized_fallback = " ".join(raw.strip().upper().split())
    return NormalizedCitation(
        citation_raw=raw,
        citation_normalized=normalized_fallback,
        citation_type=CitationType.UNKNOWN,
        jurisdiction=None,
        year=None,
    )
