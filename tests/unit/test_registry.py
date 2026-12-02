"""Unit tests for DHARANEX National Legal Source Registry and Coverage Gap tracking."""

from pathlib import Path
import sqlite3
import pytest

from dharanex.registry.loader import load_seed_registry
from dharanex.registry.models import (
    AccessStatus,
    CoverageGapRecord,
    GapReason,
    JurisdictionLevel,
    LegalSource,
    SourceCategory,
)
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.repositories import CoverageGapRepository, LegalSourceRepository


@pytest.fixture
def db_conn(tmp_path: Path):
    conn = get_database_connection(tmp_path / "registry_test.db")
    initialize_schema(conn)
    yield conn
    conn.close()


def test_seed_covers_all_states_and_uts(db_conn: sqlite3.Connection):
    """Asserts Union, all 28 States, and all 8 Union Territories are cataloged per REG-01."""
    load_seed_registry(db_conn)
    repo = LegalSourceRepository(db_conn)
    all_sources = repo.get_all()

    state_codes = {
        s.jurisdiction_code
        for s in all_sources
        if s.jurisdiction_level == JurisdictionLevel.STATE
    }
    ut_codes = {
        s.jurisdiction_code
        for s in all_sources
        if s.jurisdiction_level == JurisdictionLevel.UT
    }
    union_sources = [
        s for s in all_sources if s.jurisdiction_level == JurisdictionLevel.UNION
    ]

    assert len(state_codes) == 28, f"Expected 28 states, got {len(state_codes)}: {state_codes}"
    assert len(ut_codes) == 8, f"Expected 8 UTs, got {len(ut_codes)}: {ut_codes}"
    assert len(union_sources) >= 3


def test_seed_covers_supreme_court_and_25_high_courts(db_conn: sqlite3.Connection):
    """Asserts SCI, all 25 High Courts (with benches), tribunals, and India Code are cataloged per REG-02."""
    load_seed_registry(db_conn)
    repo = LegalSourceRepository(db_conn)

    sci = repo.get_by_category(SourceCategory.SUPREME_COURT)
    assert len(sci) >= 1
    assert any("scr.sci.gov.in" in (s.base_url or "") for s in sci)

    hcs = repo.get_by_category(SourceCategory.HIGH_COURT)
    # Count unique High Court parent names (or distinct principal seats)
    hc_names = {s.parent_court or s.name for s in hcs}
    assert len(hc_names) == 25, f"Expected 25 High Courts, got {len(hc_names)}"

    tribunals = repo.get_by_category(SourceCategory.TRIBUNAL)
    assert len(tribunals) >= 5

    central_leg = repo.get_by_category(SourceCategory.CENTRAL_LEGISLATION)
    assert any("indiacode.nic.in" in (s.base_url or "") for s in central_leg)

    # Honest coverage check: unprobed sources must NOT be marked VERIFIED_ACCESSIBLE
    assert all(
        s.access_status in (AccessStatus.UNVERIFIED, AccessStatus.COVERAGE_GAP)
        for s in repo.get_all()
    )


def test_coverage_gap_recording(db_conn: sqlite3.Connection):
    """Records a COVERAGE_GAP (e.g. CAPTCHA_GATED) and queries gaps by jurisdiction/reason per REG-03."""
    load_seed_registry(db_conn)
    gap_repo = CoverageGapRepository(db_conn)

    gap = CoverageGapRecord(
        id="gap-ecourts-1",
        source_id="in-union-ecourts-judgments",
        jurisdiction_code="in-union",
        reason=GapReason.CAPTCHA_GATED,
        details="Portal requires interactive CAPTCHA token before search results are served.",
    )
    gap_repo.insert(gap)

    gaps = gap_repo.get_by_jurisdiction("in-union")
    assert len(gaps) >= 1
    assert any(g.reason == GapReason.CAPTCHA_GATED for g in gaps)


def test_registry_idempotent_seeding(db_conn: sqlite3.Connection):
    """Calling load_seed_registry twice produces identical row counts without IntegrityError."""
    count1 = load_seed_registry(db_conn)
    count2 = load_seed_registry(db_conn)
    assert count1 == count2
    repo = LegalSourceRepository(db_conn)
    assert len(repo.get_all()) == count1
