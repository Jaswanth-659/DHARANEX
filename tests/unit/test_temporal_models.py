"""Unit tests for temporal statutory models, legislative events, and SQLite persistence."""

from datetime import date
from pathlib import Path
import pytest

from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.repositories import (
    AmendmentOperationRepository,
    LegislativeEventRepository,
    StatutoryVersionRepository,
)
from dharanex.temporal.models import (
    AmendmentOperation,
    AmendmentOperationType,
    LegislativeEvent,
    StatutoryVersion,
    VersionStatus,
)


def test_legislative_event_effective_date_precedence():
    """Prefers enforcement_date, falling back to gazette_date, then assent_date per D4-01."""
    ev_enforced = LegislativeEvent(
        id="ev-1",
        act_urn="dhnx:in:act:central:1996:26",
        assent_date=date(1996, 8, 16),
        gazette_date=date(1996, 8, 19),
        enforcement_date=date(1996, 8, 22),
        gazette_notification_ref="G.S.R. 375(E)",
    )
    assert ev_enforced.effective_date == date(1996, 8, 22)

    ev_gazette_only = LegislativeEvent(
        id="ev-2",
        act_urn="dhnx:in:act:central:1996:26",
        assent_date=date(1996, 8, 16),
        gazette_date=date(1996, 8, 19),
    )
    assert ev_gazette_only.effective_date == date(1996, 8, 19)

    ev_assent_only = LegislativeEvent(
        id="ev-3",
        act_urn="dhnx:in:act:central:1996:26",
        assent_date=date(1996, 8, 16),
    )
    assert ev_assent_only.effective_date == date(1996, 8, 16)


def test_temporal_sqlite_persistence(tmp_path: Path):
    """Persists legislative_events, statutory_versions, and amendment_operations in SQLite WAL."""
    conn = get_database_connection(tmp_path / "temporal.db")
    initialize_schema(conn)

    try:
        ev_repo = LegislativeEventRepository(conn)
        ver_repo = StatutoryVersionRepository(conn)
        amend_repo = AmendmentOperationRepository(conn)

        ev = LegislativeEvent(
            id="ev-2016",
            act_urn="dhnx:in:act:central:2016:3",
            assent_date=date(2015, 12, 31),
            gazette_date=date(2016, 1, 1),
            enforcement_date=date(2015, 10, 23),
            gazette_notification_ref="Act 3 of 2016",
        )
        ev_repo.upsert(ev)
        assert ev_repo.get_by_id("ev-2016").effective_date == date(2015, 10, 23)

        v1 = StatutoryVersion(
            id="ver-s34-1996",
            section_urn="dhnx:in:act:central:1996:26:s34",
            act_urn="dhnx:in:act:central:1996:26",
            version_number=1,
            valid_from=date(1996, 8, 22),
            valid_to=date(2015, 10, 22),
            status=VersionStatus.SUPERSEDED,
            text="Original Section 34 text (1996).",
        )
        ver_repo.upsert(v1)
        versions = ver_repo.get_by_section("dhnx:in:act:central:1996:26:s34")
        assert len(versions) == 1
        assert versions[0].valid_to == date(2015, 10, 22)

        op = AmendmentOperation(
            id="op-1",
            target_section_urn="dhnx:in:act:central:1996:26:s34",
            amending_act_urn="dhnx:in:act:central:2016:3",
            amending_section_ref="s. 18",
            operation_type=AmendmentOperationType.SUBSTITUTION,
            effective_date=date(2015, 10, 23),
            is_retrospective=True,
            saving_clause_text="Applies prospectively to court proceedings under s. 26 of Act 3 of 2016.",
            resulting_text="Amended Section 34 text (2015/2016).",
        )
        amend_repo.insert(op)
        ops = amend_repo.get_by_target_section("dhnx:in:act:central:1996:26:s34")
        assert len(ops) == 1
        assert ops[0].is_retrospective is True
        assert ops[0].operation_type == AmendmentOperationType.SUBSTITUTION
    finally:
        conn.close()
