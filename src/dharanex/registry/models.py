"""DHARANEX National Legal Source Registry Models.

Models legal information sources across the Union, all 28 Indian States,
8 Union Territories, Supreme Court, 25 High Courts and benches, district courts,
tribunals, India Code, and state gazettes per REG-01, REG-02, and REG-03.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class JurisdictionLevel(str, Enum):
    UNION = "UNION"
    STATE = "STATE"
    UT = "UT"


class SourceCategory(str, Enum):
    SUPREME_COURT = "SUPREME_COURT"
    HIGH_COURT = "HIGH_COURT"
    DISTRICT_COURT = "DISTRICT_COURT"
    TRIBUNAL = "TRIBUNAL"
    CENTRAL_LEGISLATION = "CENTRAL_LEGISLATION"
    STATE_LEGISLATION = "STATE_LEGISLATION"
    GAZETTE = "GAZETTE"


class AccessStatus(str, Enum):
    VERIFIED_ACCESSIBLE = "VERIFIED_ACCESSIBLE"
    UNVERIFIED = "UNVERIFIED"
    COVERAGE_GAP = "COVERAGE_GAP"


class GapReason(str, Enum):
    CAPTCHA_GATED = "CAPTCHA_GATED"
    AUTH_REQUIRED = "AUTH_REQUIRED"
    RATE_LIMITED = "RATE_LIMITED"
    PORTAL_UNSTABLE = "PORTAL_UNSTABLE"
    NO_DIGITAL_ARCHIVE = "NO_DIGITAL_ARCHIVE"
    UNPROBED_ENDPOINT = "UNPROBED_ENDPOINT"
    SCRAPE_PROHIBITED = "SCRAPE_PROHIBITED"


class LegalSource(BaseModel):
    """Canonical registry entry for an Indian primary legal source."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    jurisdiction_code: str
    jurisdiction_name: str
    jurisdiction_level: JurisdictionLevel
    category: SourceCategory
    parent_court: Optional[str] = None
    bench_name: Optional[str] = None
    base_url: Optional[str] = None
    source_tier: str = "OFFICIAL_PRIMARY"
    access_status: AccessStatus = AccessStatus.UNVERIFIED
    notes: Optional[str] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class CoverageGapRecord(BaseModel):
    """Explicit record of an inaccessible, restricted, or unprobed legal source per REG-03."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_id: str
    jurisdiction_code: str
    reason: GapReason
    details: Optional[str] = None
    detected_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
