"""DHARANEX Temporal Statutory Models.

Models point-in-time statutory version trees, legislative milestone dates
(assent, gazette publication, enforcement), and discrete amendment operations
(insertions, substitutions, omissions, repeals, saving clauses) per TEMP-01..03.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class VersionStatus(str, Enum):
    IN_FORCE = "IN_FORCE"
    SUPERSEDED = "SUPERSEDED"
    REPEALED = "REPEALED"
    NOT_YET_IN_FORCE = "NOT_YET_IN_FORCE"


class AmendmentOperationType(str, Enum):
    INSERTION = "INSERTION"
    SUBSTITUTION = "SUBSTITUTION"
    OMISSION = "OMISSION"
    REPEAL = "REPEAL"
    SAVING_CLAUSE = "SAVING_CLAUSE"


class LegislativeEvent(BaseModel):
    """Tracks legislative milestones for an Act or Amendment per TEMP-02."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    act_urn: str
    assent_date: Optional[date] = None
    gazette_date: Optional[date] = None
    enforcement_date: Optional[date] = None
    gazette_notification_ref: Optional[str] = None
    notes: Optional[str] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    @property
    def effective_date(self) -> Optional[date]:
        """Precedence per D4-01: enforcement_date > gazette_date > assent_date."""
        return self.enforcement_date or self.gazette_date or self.assent_date


class StatutoryVersion(BaseModel):
    """Point-in-time version of a statutory section with explicit validity bounds per TEMP-01."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    section_urn: str
    act_urn: str
    version_number: int
    valid_from: date
    valid_to: Optional[date] = None  # None means currently in force / open-ended
    status: VersionStatus = VersionStatus.IN_FORCE
    text: str
    legislative_event_id: Optional[str] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class AmendmentOperation(BaseModel):
    """Discrete amendment transaction linked to an Amending Act per TEMP-03."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    target_section_urn: str
    amending_act_urn: str
    amending_section_ref: Optional[str] = None
    operation_type: AmendmentOperationType
    effective_date: date
    is_retrospective: bool = False
    saving_clause_text: Optional[str] = None
    resulting_text: Optional[str] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
