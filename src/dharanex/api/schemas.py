"""Typed Pydantic API Response Schemas for DHARANEX Knowledge Graph Explorer."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from dharanex.graph.models import (
    EdgeEvidenceRecord,
    EdgeType,
    EffectiveVerificationStatus,
    GraphNode,
    NeighborhoodEdge,
    NodeType,
)


class HealthResponse(BaseModel):
    status: str = "ok"
    bind_host: str = "127.0.0.1"
    node_count: int = 0
    edge_count: int = 0
    evidence_count: int = 0
    decision_count: int = 0
    statutory_version_count: int = 0


class SearchResultItem(BaseModel):
    id: str
    node_type: Optional[NodeType] = None
    doc_type: Optional[str] = None
    label: str
    canonical_urn: Optional[str] = None
    snippet: Optional[str] = None
    bm25_score: Optional[float] = None
    archive_bucket: str = "MAIN_ARCHIVE"  # MAIN_ARCHIVE or HISTORICAL_ARCHIVE
    has_historical_law_indicator: bool = False


class SearchResponse(BaseModel):
    query: str
    total: int
    items: List[SearchResultItem] = Field(default_factory=list)


class NeighborhoodResponse(BaseModel):
    center_node_id: str
    depth: int
    limit: int
    truncated: bool = False
    nodes: List[GraphNode] = Field(default_factory=list)
    edges: List[NeighborhoodEdge] = Field(default_factory=list)


class StatutoryVersionSummary(BaseModel):
    version_number: int
    valid_from: str
    valid_to: Optional[str] = None
    status: str
    text: str


class NodeDetailResponse(BaseModel):
    node: GraphNode
    archive_bucket: str = "MAIN_ARCHIVE"
    has_historical_law_indicator: bool = False
    historical_law_note: Optional[str] = None
    citation_aliases: List[Dict[str, Any]] = Field(default_factory=list)
    provenance_sha256: Optional[str] = None
    statutory_versions: List[StatutoryVersionSummary] = Field(default_factory=list)
    connected_edge_count: int = 0


class EdgeEvidenceResponse(BaseModel):
    edge_id: str
    source_id: str
    target_id: str
    edge_type: EdgeType
    treatment: Optional[str] = None
    effective_status: EffectiveVerificationStatus
    verified_count: int
    unverified_count: int
    ambiguous_count: int
    awaiting_review_count: int
    evidence: List[EdgeEvidenceRecord] = Field(default_factory=list)


class DocumentProvenanceResponse(BaseModel):
    sha256: str
    file_size_bytes: int
    mime_type: str
    vault_relative_path: str
    integrity_verified_at: str
    acquisitions: List[Dict[str, Any]] = Field(default_factory=list)
