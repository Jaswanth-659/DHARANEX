"""DHARANEX Provenance, Status & Judicial Treatment Models.

Explicitly decouples file integrity, source classification, digital authenticity,
and relational judicial treatment per D-05, D-11, D-12, and D-14.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class SourceTier(str, Enum):
    """Source classification tier for acquired legal documents per D-11.

    Official source tier does NOT prove file integrity or signature authenticity.
    """

    OFFICIAL_PRIMARY = "OFFICIAL_PRIMARY"
    VERIFIED_PUBLIC_ARCHIVE = "VERIFIED_PUBLIC_ARCHIVE"
    SECONDARY_DISCOVERY = "SECONDARY_DISCOVERY"


class SignatureStatus(str, Enum):
    """Digital cryptographic signature verification status per D-11."""

    UNVERIFIED = "UNVERIFIED"
    VALID_DIGITAL_SIGNATURE = "VALID_DIGITAL_SIGNATURE"
    INVALID_SIGNATURE = "INVALID_SIGNATURE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class AuthorityStatus(str, Enum):
    """Precedential authority status of a legal decision per D-11.

    In Phase 1 metadata, authority defaults strictly to UNASSESSED / UNKNOWN
    and is never inferred from source tier or checksums.
    """

    UNASSESSED = "UNASSESSED"
    UNKNOWN = "UNKNOWN"


class JudicialTreatmentType(str, Enum):
    """Judicial treatment relationship types between decisions per D-12."""

    AFFIRMED = "AFFIRMED"
    DISTINGUISHED = "DISTINGUISHED"
    OVERRULED = "OVERRULED"
    DOUBTED = "DOUBTED"
    CITED_NEUTRAL = "CITED_NEUTRAL"


class ContentObjectRecord(BaseModel):
    """Relational record for a content object in the vault per D-05."""

    model_config = ConfigDict(frozen=True)

    sha256: str
    file_size_bytes: int
    mime_type: str
    vault_relative_path: str
    integrity_verified_at: str
    created_at: str


class AcquisitionRecord(BaseModel):
    """Relational record for an acquisition event per D-05, D-06, and D-14.

    Multiple acquisition events can reference the same content object SHA-256.
    """

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sha256: str
    source_url: str
    acquisition_timestamp: str
    collector_name: str
    collector_version: str
    collection_method: str
    source_tier: SourceTier
    http_status: Optional[int] = None
    http_etag: Optional[str] = None
    http_last_modified: Optional[str] = None
    license_type: str
    license_terms_url: Optional[str] = None
    signature_status: SignatureStatus = SignatureStatus.UNVERIFIED
    signature_evidence: Optional[Dict[str, Any]] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class JudicialTreatmentRecord(BaseModel):
    """Evidence-backed judicial treatment relationship between decisions per D-12."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_decision_id: str
    target_decision_id: str
    treatment_type: JudicialTreatmentType
    source_paragraphs: Optional[str] = None
    treatment_date: str
    extraction_method: str
    verification_status: str
    notes: Optional[str] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
