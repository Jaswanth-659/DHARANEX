"""DHARANEX Internal Legal Identity Engine.

Anchors canonical identities in stable, normalized internal legal decision and statute keys.
Decouples internal canonical identity from external citation aliases per D-01, D-02, and D-03.
"""

from __future__ import annotations

import re
import uuid
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

DHARANEX_NAMESPACE_UUID: uuid.UUID = uuid.UUID("d0b92d70-388b-4a5e-b816-018f6f59bf51")


class CanonicalEntity(BaseModel):
    """Structured representation of a parsed canonical legal entity URN."""

    model_config = ConfigDict(frozen=True)

    urn: str
    container_urn: str
    fragment: Optional[str] = None
    entity_type: str = Field(description="'decision' or 'act'")
    jurisdiction: str

    # Decision-specific attributes
    case_slug: Optional[str] = None
    decision_date: Optional[str] = None
    decision_type: Optional[str] = None
    ordinal: Optional[int] = None

    # Statute-specific attributes
    year: Optional[int] = None
    act_number: Optional[int] = None
    section: Optional[str] = None


def derive_entity_uuid(internal_canonical_key: str) -> str:
    """Derive deterministic RFC 4122 UUIDv5 string from a normalized internal canonical key.

    Per D-01, internal identity derives from the normalized internal legal key,
    not directly from external citations or CNRs.
    """
    normalized_key = internal_canonical_key.strip().lower()
    return str(uuid.uuid5(DHARANEX_NAMESPACE_UUID, normalized_key))


def generate_internal_decision_urn(
    jurisdiction: str,
    case_slug: str,
    decision_date: str,
    decision_type: str,
    ordinal: int = 1,
    fragment: Optional[str] = None,
) -> str:
    """Generate canonical URN for an individual judicial decision or order per D-01 and D-03.

    Format:
        dhnx:in:decision:{jurisdiction}:{case_slug}:{decision_date}:{decision_type}:{ordinal}[#{fragment}]
    """
    j_clean = jurisdiction.strip().lower()
    slug_clean = case_slug.strip().lower()
    date_clean = decision_date.strip().lower()
    type_clean = decision_type.strip().lower()
    container_urn = f"dhnx:in:decision:{j_clean}:{slug_clean}:{date_clean}:{type_clean}:{ordinal}"
    if fragment:
        frag_clean = fragment.strip().lstrip("#")
        return f"{container_urn}#{frag_clean}"
    return container_urn


def generate_statute_urn(
    jurisdiction: str,
    year: int,
    act_number: int,
    section: Optional[str] = None,
    fragment: Optional[str] = None,
) -> str:
    """Generate canonical URN for a statute or statutory section per D-03.

    Format:
        dhnx:in:act:{jurisdiction}:{year}:{act_number}[:s{section}][#{fragment}]
    """
    j_clean = jurisdiction.strip().lower()
    base = f"dhnx:in:act:{j_clean}:{year}:{act_number}"
    if section:
        s_clean = section.strip().lstrip("sS")
        base = f"{base}:s{s_clean}"
    if fragment:
        frag_clean = fragment.strip().lstrip("#")
        return f"{base}#{frag_clean}"
    return base


def parse_canonical_urn(urn: str) -> CanonicalEntity:
    """Parse a DHARANEX canonical URN into its structured components losslessly.

    Supports two-tier container URN and fragment identifier extraction per D-03.
    """
    cleaned = urn.strip()
    fragment = None
    if "#" in cleaned:
        container_urn, fragment = cleaned.split("#", 1)
    else:
        container_urn = cleaned

    parts = container_urn.split(":")
    if len(parts) < 4 or parts[0] != "dhnx" or parts[1] != "in":
        raise ValueError(f"Invalid DHARANEX URN scheme: {urn}")

    entity_type = parts[2].lower()
    jurisdiction = parts[3].lower()

    if entity_type == "decision":
        # Format: dhnx:in:decision:{jurisdiction}:{case_slug}:{decision_date}:{decision_type}:{ordinal}
        if len(parts) != 8:
            raise ValueError(f"Invalid decision URN segment count ({len(parts)} != 8): {urn}")
        case_slug = parts[4]
        decision_date = parts[5]
        decision_type = parts[6]
        try:
            ordinal = int(parts[7])
        except ValueError:
            raise ValueError(f"Ordinal must be an integer in decision URN: {urn}")

        return CanonicalEntity(
            urn=cleaned,
            container_urn=container_urn,
            fragment=fragment,
            entity_type="decision",
            jurisdiction=jurisdiction,
            case_slug=case_slug,
            decision_date=decision_date,
            decision_type=decision_type,
            ordinal=ordinal,
        )

    elif entity_type == "act":
        # Format: dhnx:in:act:{jurisdiction}:{year}:{act_number}[:s{section}]
        if len(parts) < 6:
            raise ValueError(f"Invalid statute URN format: {urn}")
        try:
            year = int(parts[4])
            act_number = int(parts[5])
        except ValueError:
            raise ValueError(f"Year and Act number must be integers in statute URN: {urn}")

        section = None
        if len(parts) >= 7 and parts[6].startswith("s"):
            section = parts[6][1:]

        return CanonicalEntity(
            urn=cleaned,
            container_urn=container_urn,
            fragment=fragment,
            entity_type="act",
            jurisdiction=jurisdiction,
            year=year,
            act_number=act_number,
            section=section,
        )

    else:
        raise ValueError(f"Unsupported DHARANEX entity type: {entity_type}")
