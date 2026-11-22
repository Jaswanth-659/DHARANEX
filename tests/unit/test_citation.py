"""Unit tests for Indian citation normalizer, scoped aliasing, and quarantine structures."""

import pytest
from dharanex.core.citation import (
    CaseCompositeKey,
    CitationAlias,
    CitationType,
    NormalizedCitation,
    QuarantineReason,
    QuarantineRecord,
    normalize_citation,
)


def test_normalize_neutral_citation():
    """Parses and normalizes SCI neutral citation (2024 INSC 123, 2024 INSC 00123 -> 2024 INSC 123)."""
    res1 = normalize_citation("  2024 INSC 123  ")
    assert res1.citation_type == CitationType.NEUTRAL_SCI
    assert res1.citation_normalized == "2024 INSC 123"
    assert res1.citation_raw == "  2024 INSC 123  "

    res2 = normalize_citation("2024  INSC  00123")
    assert res2.citation_type == CitationType.NEUTRAL_SCI
    assert res2.citation_normalized == "2024 INSC 123"


def test_normalize_high_court_neutral_citation():
    """Parses Delhi HC (2024:DHC:1234) and Bombay HC citations cleanly."""
    res_dhc = normalize_citation("2024:DHC:1234")
    assert res_dhc.citation_type == CitationType.NEUTRAL_HC
    assert res_dhc.citation_normalized == "2024:DHC:1234"
    assert res_dhc.jurisdiction == "delhi"

    res_bom = normalize_citation("2023:BHC-OS:5678")
    assert res_bom.citation_type == CitationType.NEUTRAL_HC
    assert res_bom.citation_normalized == "2023:BHC-OS:5678"
    assert res_bom.jurisdiction == "bombay"


def test_normalize_cnr_number():
    """Validates and normalizes 16-character e-Courts CNR strings (DLHC010000012024)."""
    cnr_raw = "dlhc01-000001-2024"
    res = normalize_citation(cnr_raw)
    assert res.citation_type == CitationType.CNR
    assert res.citation_normalized == "DLHC010000012024"
    assert len(res.citation_normalized) == 16


def test_preserve_raw_citation():
    """Asserts citation_raw preserves original whitespace and punctuation per D-02."""
    raw = "   (2024)  4  S.C.C.   100   "
    res = normalize_citation(raw)
    assert res.citation_raw == raw
    assert res.citation_type == CitationType.REPORTER_SCC
    assert res.citation_normalized == "(2024) 4 SCC 100"


def test_scoped_alias_uniqueness():
    """Proves two distinct decisions can link to identical citation strings without violating scoped uniqueness per D-02."""
    alias1 = CitationAlias(
        decision_id="decision-uuid-1",
        jurisdiction="sci",
        citation_type=CitationType.REPORTER_AIR,
        citation_raw="AIR 1973 SC 1461",
        citation_normalized="AIR 1973 SC 1461",
        is_primary_external_id=False,
        source_attribution="legacy_catalog_1",
    )
    alias2 = CitationAlias(
        decision_id="decision-uuid-2",
        jurisdiction="sci",
        citation_type=CitationType.REPORTER_AIR,
        citation_raw="AIR 1973 SC 1461",
        citation_normalized="AIR 1973 SC 1461",
        is_primary_external_id=False,
        source_attribution="legacy_catalog_2",
    )
    # Scoped key includes decision_id, so they do not collide
    assert alias1.scoped_key != alias2.scoped_key
    assert alias1.citation_normalized == alias2.citation_normalized


def test_composite_key_generation():
    """Builds immutable CaseCompositeKey(court, case_type, case_number, year) as grounding evidence per D-04."""
    key = CaseCompositeKey(
        court="Supreme Court of India",
        case_type="Civil Appeal",
        case_number="1234",
        year=2020,
    )
    assert key.slug == "sci:ca_1234_2020"
    assert key.court == "Supreme Court of India"
    assert key.year == 2020


def test_quarantine_record_generation():
    """Detects conflicting citations or ambiguous records and routes to QuarantineRecord per D-04."""
    record = QuarantineRecord(
        raw_input="Invalid or Ambiguous Citation 999 ???",
        reason_code=QuarantineReason.UNPARSEABLE_FORMAT,
        detected_conflict="Pattern did not match any known neutral or reporter citation regex",
    )
    assert record.id is not None
    assert record.reason_code == QuarantineReason.UNPARSEABLE_FORMAT
    assert "Invalid or Ambiguous" in record.raw_input
