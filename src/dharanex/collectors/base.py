"""DHARANEX Extensible Collector Base Interface.

Jurisdiction-independent BaseCollector interface per ADAPT-01.
Allows new courts, tribunals, or state gazettes to be onboarded without
modifying core pipeline logic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from dharanex.core.provenance import SignatureStatus, SourceTier


class CollectionRequest(BaseModel):
    """Input specification for a collector acquisition run."""

    model_config = ConfigDict(frozen=True)

    jurisdiction: str
    target_url: Optional[str] = None
    local_file_path: Optional[Path] = None
    doc_type: str = "judgment"
    year: int = 2024
    params: Dict[str, Any] = Field(default_factory=dict)


class CollectedArtifact(BaseModel):
    """Raw acquired payload + provenance metadata produced by a Collector."""

    model_config = ConfigDict(frozen=True)

    raw_bytes: bytes
    jurisdiction: str
    doc_type: str
    year: int
    ext: str
    mime_type: str
    source_url: str
    collection_method: str
    source_tier: SourceTier = SourceTier.OFFICIAL_PRIMARY
    http_status: Optional[int] = None
    http_etag: Optional[str] = None
    http_last_modified: Optional[str] = None
    license_type: str = "OGDL_INDIA"
    license_terms_url: Optional[str] = None
    signature_status: SignatureStatus = SignatureStatus.UNVERIFIED
    signature_evidence: Optional[Dict[str, Any]] = None
    acquisition_timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class BaseCollector(ABC):
    """Abstract base class for all primary source collectors."""

    source_id: str
    collector_name: str
    collector_version: str = "0.1.0"

    @abstractmethod
    def collect(self, request: CollectionRequest) -> List[CollectedArtifact]:
        """Acquire raw document artifacts for the given request."""
