"""Unit tests for DHARANEX internal legal identity engine."""

import uuid
import pytest
from dharanex.core.identity import (
    DHARANEX_NAMESPACE_UUID,
    CanonicalEntity,
    derive_entity_uuid,
    generate_internal_decision_urn,
    generate_statute_urn,
    parse_canonical_urn,
)


def test_namespace_uuid():
    """Namespace UUID must match the fixed DHARANEX specification."""
    assert DHARANEX_NAMESPACE_UUID == uuid.UUID("d0b92d70-388b-4a5e-b816-018f6f59bf51")


def test_generate_internal_decision_urn():
    """URN format matches dhnx:in:decision:{jurisdiction}:{case_slug}:{date}:{type}:{ordinal} per D-01."""
    urn = generate_internal_decision_urn(
        jurisdiction="sci",
        case_slug="ca_1234_2020",
        decision_date="2024-01-15",
        decision_type="judgment",
        ordinal=1,
    )
    assert urn == "dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1"


def test_multiple_orders_same_case():
    """Distinct decisions/orders in the same case produce distinct canonical URNs and UUIDv5s per D-01."""
    order_urn = generate_internal_decision_urn(
        jurisdiction="sci",
        case_slug="ca_1234_2020",
        decision_date="2024-01-15",
        decision_type="order",
        ordinal=1,
    )
    judgment_urn = generate_internal_decision_urn(
        jurisdiction="sci",
        case_slug="ca_1234_2020",
        decision_date="2024-01-15",
        decision_type="judgment",
        ordinal=1,
    )
    second_order_urn = generate_internal_decision_urn(
        jurisdiction="sci",
        case_slug="ca_1234_2020",
        decision_date="2024-01-15",
        decision_type="order",
        ordinal=2,
    )

    assert order_urn != judgment_urn
    assert order_urn != second_order_urn

    order_uuid = derive_entity_uuid(order_urn)
    judgment_uuid = derive_entity_uuid(judgment_urn)
    second_order_uuid = derive_entity_uuid(second_order_urn)

    assert order_uuid != judgment_uuid
    assert order_uuid != second_order_uuid
    # Verify valid RFC 4122 UUID strings
    assert uuid.UUID(order_uuid).version == 5
    assert uuid.UUID(judgment_uuid).version == 5


def test_generate_canonical_urn_statute():
    """URN format matches dhnx:in:act:{jurisdiction}:{year}:{act_num} and :s{section}."""
    act_urn = generate_statute_urn(jurisdiction="central", year=1996, act_number=26)
    assert act_urn == "dhnx:in:act:central:1996:26"

    section_urn = generate_statute_urn(
        jurisdiction="central", year=1996, act_number=26, section="34"
    )
    assert section_urn == "dhnx:in:act:central:1996:26:s34"


def test_two_tier_fragment_urns():
    """Paragraph fragment #p45 and clause fragment #cl_2_a parse and format correctly per D-03."""
    urn_with_p = generate_internal_decision_urn(
        jurisdiction="sci",
        case_slug="ca_1234_2020",
        decision_date="2024-01-15",
        decision_type="judgment",
        ordinal=1,
        fragment="p45",
    )
    assert urn_with_p == "dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1#p45"

    parsed = parse_canonical_urn(urn_with_p)
    assert parsed.container_urn == "dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1"
    assert parsed.fragment == "p45"
    assert parsed.entity_type == "decision"
    assert parsed.jurisdiction == "sci"
    assert parsed.case_slug == "ca_1234_2020"
    assert parsed.decision_date == "2024-01-15"
    assert parsed.decision_type == "judgment"
    assert parsed.ordinal == 1

    # Statute with clause fragment
    statute_with_cl = generate_statute_urn(
        jurisdiction="central", year=1996, act_number=26, section="34", fragment="cl_2_a"
    )
    assert statute_with_cl == "dhnx:in:act:central:1996:26:s34#cl_2_a"
    parsed_statute = parse_canonical_urn(statute_with_cl)
    assert parsed_statute.container_urn == "dhnx:in:act:central:1996:26:s34"
    assert parsed_statute.fragment == "cl_2_a"
    assert parsed_statute.entity_type == "act"
    assert parsed_statute.jurisdiction == "central"
    assert parsed_statute.year == 1996
    assert parsed_statute.act_number == 26
    assert parsed_statute.section == "34"


def test_derive_entity_uuid_stability():
    """Normalized internal key produces identical RFC 4122 UUIDv5 across calls and case variations."""
    key1 = "dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1"
    key2 = "  DHNX:IN:DECISION:SCI:CA_1234_2020:2024-01-15:JUDGMENT:1  "
    uuid1 = derive_entity_uuid(key1)
    uuid2 = derive_entity_uuid(key2)
    assert uuid1 == uuid2
    assert uuid.UUID(uuid1).version == 5


def test_parse_canonical_urn_roundtrip():
    """Parsing a generated URN extracts all entity components losslessly."""
    original_urn = "dhnx:in:decision:delhi:wp_c_567_2023:2023-11-20:order:1"
    parsed = parse_canonical_urn(original_urn)
    reconstructed = generate_internal_decision_urn(
        jurisdiction=parsed.jurisdiction,
        case_slug=parsed.case_slug,
        decision_date=parsed.decision_date,
        decision_type=parsed.decision_type,
        ordinal=parsed.ordinal,
        fragment=parsed.fragment,
    )
    assert reconstructed == original_urn


def test_parse_canonical_urn_invalid():
    """Invalid URN strings raise ValueError."""
    with pytest.raises(ValueError, match="Invalid DHARANEX URN scheme"):
        parse_canonical_urn("https://sci.gov.in/judgment/123")
    with pytest.raises(ValueError, match="Unsupported DHARANEX entity type"):
        parse_canonical_urn("dhnx:in:unknown:123")
