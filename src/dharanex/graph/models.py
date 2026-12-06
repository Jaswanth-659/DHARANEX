"""DHARANEX Typed Knowledge Graph Models (GRAPH-01, CITE-02)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from dharanex.core.provenance import JudicialTreatmentType


class NodeType(str, Enum):
    COURT = "COURT"
    JUDGE = "JUDGE"
    JUDGMENT = "JUDGMENT"
    ACT = "ACT"
    SECTION = "SECTION"
    AMENDMENT = "AMENDMENT"
    PARTY = "PARTY"


class EdgeType(str, Enum):
    DECIDED_BY = "DECIDED_BY"
    CITES = "CITES"
    AMENDS = "AMENDS"
    REPEALS = "REPEALS"
    INTERPRETS = "INTERPRETS"
    PART_OF = "PART_OF"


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


class TraversalStep(BaseModel):
    """Result row from a bounded recursive CTE graph traversal."""

    model_config = ConfigDict(frozen=True)

    source_id: str
    target_id: str
    edge_type: EdgeType
    treatment: Optional[JudicialTreatmentType] = None
    depth: int
    path: str
