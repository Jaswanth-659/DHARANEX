"""DHARANEX Typed Knowledge Graph Models (GRAPH-01, GRAPH-03, CITE-02)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from dharanex.core.provenance import JudicialTreatmentType


class NodeType(str, Enum):
    JURISDICTION = "JURISDICTION"
    COURT = "COURT"
    JUDGE = "JUDGE"
    JUDGMENT = "JUDGMENT"
    ACT = "ACT"
    SECTION = "SECTION"
    SUBSECTION = "SUBSECTION"
    LEGAL_PRINCIPLE = "LEGAL_PRINCIPLE"
    LEGAL_ISSUE = "LEGAL_ISSUE"
    PARAGRAPH = "PARAGRAPH"
    AMENDMENT = "AMENDMENT"
    PARTY = "PARTY"


class EdgeType(str, Enum):
    DECIDED_BY = "DECIDED_BY"
    CITES = "CITES"
    FOLLOWS = "FOLLOWS"
    APPLIES = "APPLIES"
    DISTINGUISHES = "DISTINGUISHES"
    OVERRULES = "OVERRULES"
    REVERSES = "REVERSES"
    AFFIRMS = "AFFIRMS"
    AMENDS = "AMENDS"
    REPEALS = "REPEALS"
    INTERPRETS = "INTERPRETS"
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    CONTAINS = "CONTAINS"
    RAISES = "RAISES"
    PART_OF = "PART_OF"


class EvidenceVerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    UNVERIFIED_AI = "UNVERIFIED_AI"
    AMBIGUOUS = "AMBIGUOUS"
    AWAITING_REVIEW = "AWAITING_REVIEW"


class EffectiveVerificationStatus(str, Enum):
    """Honest edge-level aggregation; never lets verified evidence hide unverified evidence."""

    VERIFIED_ONLY = "VERIFIED_ONLY"
    MIXED_EVIDENCE = "MIXED_EVIDENCE"
    UNVERIFIED_AI = "UNVERIFIED_AI"
    AMBIGUOUS = "AMBIGUOUS"
    AWAITING_REVIEW = "AWAITING_REVIEW"
    NO_EVIDENCE = "NO_EVIDENCE"


class GraphNode(BaseModel):
    """Typed entity node in the SQLite knowledge graph."""

    model_config = ConfigDict(frozen=True)

    id: str
    node_type: NodeType
    label: str
    canonical_urn: Optional[str] = None
    properties: Dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class GraphEdge(BaseModel):
    """Typed relationship edge with optional judicial treatment classification."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_id: str
    target_id: str
    edge_type: EdgeType
    treatment: Optional[JudicialTreatmentType] = None
    properties: Dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class EdgeEvidenceRecord(BaseModel):
    """1:N evidence record supporting a graph edge with independent verification status."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    edge_id: str
    source_paragraph: Optional[str] = None
    relevant_passage: Optional[str] = None
    extraction_method: str
    extractor_version: str = "0.1.0"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    verification_status: EvidenceVerificationStatus = (
        EvidenceVerificationStatus.AWAITING_REVIEW
    )
    applicable_date: Optional[str] = None
    jurisdiction: Optional[str] = None
    source_sha256: Optional[str] = None
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class EdgeVerificationSummary(BaseModel):
    """Per-edge verification breakdown preserving independent evidence states."""

    model_config = ConfigDict(frozen=True)

    edge_id: str
    total_evidence: int = 0
    verified_count: int = 0
    unverified_count: int = 0
    ambiguous_count: int = 0
    awaiting_review_count: int = 0
    effective_status: EffectiveVerificationStatus = EffectiveVerificationStatus.NO_EVIDENCE


class NeighborhoodEdge(BaseModel):
    """Edge returned in bounded neighbourhood queries with its verification summary."""

    model_config = ConfigDict(frozen=True)

    id: str
    source_id: str
    target_id: str
    edge_type: EdgeType
    treatment: Optional[JudicialTreatmentType] = None
    properties: Dict[str, Any] = Field(default_factory=dict)
    verification_summary: EdgeVerificationSummary


class NeighborhoodResult(BaseModel):
    """Bounded subgraph centred on a legal entity."""

    model_config = ConfigDict(frozen=True)

    center_node_id: str
    depth: int
    limit: int
    truncated: bool = False
    nodes: List[GraphNode] = Field(default_factory=list)
    edges: List[NeighborhoodEdge] = Field(default_factory=list)


class TraversalStep(BaseModel):
    """Result row from a bounded recursive CTE graph traversal."""

    model_config = ConfigDict(frozen=True)

    source_id: str
    target_id: str
    edge_type: EdgeType
    treatment: Optional[JudicialTreatmentType] = None
    depth: int
    path: str
