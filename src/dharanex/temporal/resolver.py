"""DHARANEX Point-in-Time Statutory Resolution Engine.

Builds and queries statutory version trees in SQLite, reconstructing the
exact text of any section on any arbitrary historical date per TEMP-01..04.
"""

from __future__ import annotations

from datetime import date, timedelta
from enum import Enum
import sqlite3
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from dharanex.storage.repositories import (
    AmendmentOperationRepository,
    StatutoryVersionRepository,
)
from dharanex.temporal.models import (
    AmendmentOperation,
    AmendmentOperationType,
    StatutoryVersion,
    VersionStatus,
)


class TemporalResolutionStatus(str, Enum):
    IN_FORCE = "IN_FORCE"
    NOT_IN_FORCE = "NOT_IN_FORCE"
    REPEALED = "REPEALED"
    NOT_FOUND = "NOT_FOUND"


class PointInTimeResult(BaseModel):
    """Result of resolving a statutory section at a target historical date."""

    model_config = ConfigDict(frozen=True)

    section_urn: str
    query_date: date
    status: TemporalResolutionStatus
    version_number: Optional[int] = None
    valid_from: Optional[date] = None
    valid_to: Optional[date] = None
    text: Optional[str] = None
    applicable_saving_clauses: List[str] = Field(default_factory=list)
    amending_act_urns: List[str] = Field(default_factory=list)


class TemporalResolver:
    """Manages statutory version trees and resolves point-in-time legal text."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.ver_repo = StatutoryVersionRepository(conn)
        self.amend_repo = AmendmentOperationRepository(conn)

    def register_initial_version(
        self,
        section_urn: str,
        act_urn: str,
        effective_date: date,
        text: str,
        legislative_event_id: Optional[str] = None,
    ) -> StatutoryVersion:
        """Register version 1 of a statutory provision."""
        v1 = StatutoryVersion(
            section_urn=section_urn,
            act_urn=act_urn,
            version_number=1,
            valid_from=effective_date,
            valid_to=None,
            status=VersionStatus.IN_FORCE,
            text=text,
            legislative_event_id=legislative_event_id,
        )
        self.ver_repo.upsert(v1)
        return v1

    def apply_amendment(self, op: AmendmentOperation) -> StatutoryVersion:
        """Apply a discrete amendment operation and update the section's version tree."""
        self.amend_repo.insert(op)
        existing_versions = self.ver_repo.get_by_section(op.target_section_urn)

        if not existing_versions:
            if op.operation_type == AmendmentOperationType.INSERTION:
                act_urn = ":".join(op.target_section_urn.split(":")[:-1])
                new_ver = StatutoryVersion(
                    section_urn=op.target_section_urn,
                    act_urn=act_urn,
                    version_number=1,
                    valid_from=op.effective_date,
                    valid_to=None,
                    status=VersionStatus.IN_FORCE,
                    text=op.resulting_text or "",
                )
                self.ver_repo.upsert(new_ver)
                return new_ver
            raise ValueError(
                f"Cannot apply {op.operation_type.value} to unknown section {op.target_section_urn}"
            )

        latest = existing_versions[-1]
        # Close prior version one day before new effective_date
        closed_prior = latest.model_copy(
            update={
                "valid_to": op.effective_date - timedelta(days=1),
                "status": VersionStatus.SUPERSEDED,
            }
        )
        self.ver_repo.upsert(closed_prior)

        next_num = latest.version_number + 1
        if op.operation_type in (AmendmentOperationType.REPEAL, AmendmentOperationType.OMISSION):
            new_status = VersionStatus.REPEALED
            new_text = ""
        else:
            new_status = VersionStatus.IN_FORCE
            new_text = op.resulting_text if op.resulting_text is not None else latest.text

        new_ver = StatutoryVersion(
            section_urn=op.target_section_urn,
            act_urn=latest.act_urn,
            version_number=next_num,
            valid_from=op.effective_date,
            valid_to=None,
            status=new_status,
            text=new_text,
        )
        self.ver_repo.upsert(new_ver)
        return new_ver

    def resolve_at_date(self, section_urn: str, query_date: date) -> PointInTimeResult:
        """Reconstruct the exact statutory text of section_urn as it stood on query_date."""
        versions = self.ver_repo.get_by_section(section_urn)
        if not versions:
            return PointInTimeResult(
                section_urn=section_urn,
                query_date=query_date,
                status=TemporalResolutionStatus.NOT_FOUND,
            )

        earliest = versions[0]
        if query_date < earliest.valid_from:
            return PointInTimeResult(
                section_urn=section_urn,
                query_date=query_date,
                status=TemporalResolutionStatus.NOT_IN_FORCE,
            )

        ops = self.amend_repo.get_by_target_section(section_urn)
        active_ops = [op for op in ops if op.effective_date <= query_date]
        saving_clauses = [
            op.saving_clause_text for op in active_ops if op.saving_clause_text
        ]
        amending_acts = list(dict.fromkeys(op.amending_act_urn for op in active_ops))

        for ver in versions:
            in_lower = query_date >= ver.valid_from
            in_upper = ver.valid_to is None or query_date <= ver.valid_to
            if in_lower and in_upper:
                if ver.status == VersionStatus.REPEALED:
                    return PointInTimeResult(
                        section_urn=section_urn,
                        query_date=query_date,
                        status=TemporalResolutionStatus.REPEALED,
                        version_number=ver.version_number,
                        valid_from=ver.valid_from,
                        valid_to=ver.valid_to,
                        text=None,
                        applicable_saving_clauses=saving_clauses,
                        amending_act_urns=amending_acts,
                    )
                return PointInTimeResult(
                    section_urn=section_urn,
                    query_date=query_date,
                    status=TemporalResolutionStatus.IN_FORCE,
                    version_number=ver.version_number,
                    valid_from=ver.valid_from,
                    valid_to=ver.valid_to,
                    text=ver.text,
                    applicable_saving_clauses=saving_clauses,
                    amending_act_urns=amending_acts,
                )

        return PointInTimeResult(
            section_urn=section_urn,
            query_date=query_date,
            status=TemporalResolutionStatus.NOT_FOUND,
        )
