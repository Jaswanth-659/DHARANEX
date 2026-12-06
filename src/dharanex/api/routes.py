"""DHARANEX Local FastAPI Route Handlers (API-01, HIST-01, HIST-02)."""

from __future__ import annotations

import re
import sqlite3
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Path as ApiPath, Query, Request

from dharanex.api.schemas import (
    DocumentProvenanceResponse,
    EdgeEvidenceResponse,
    HealthResponse,
    NeighborhoodResponse,
    NodeDetailResponse,
    SearchResponse,
    SearchResultItem,
    StatutoryVersionSummary,
)
from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import (
    EdgeType,
    EffectiveVerificationStatus,
    NodeType,
)
from dharanex.search.fts5 import Fts5SearchEngine
from dharanex.storage.repositories import (
    AcquisitionRepository,
    CitationAliasRepository,
    ContentObjectRepository,
    DecisionRepository,
    StatutoryVersionRepository,
)

router = APIRouter(prefix="/api")

_RE_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")
_RE_SAFE_ID = re.compile(r"^[A-Za-z0-9:_\-\.]+$")


def get_db(request: Request) -> sqlite3.Connection:
    return request.app.state.db_conn


def _validate_safe_id(value: str, name: str) -> str:
    if not value or ".." in value or "/" in value or "\\" in value or not _RE_SAFE_ID.match(value):
        raise HTTPException(status_code=422, detail=f"Invalid {name} identifier format")
    return value


@router.get("/health", response_model=HealthResponse)
def health(conn: sqlite3.Connection = Depends(get_db)) -> HealthResponse:
    node_count = conn.execute("SELECT COUNT(*) FROM graph_nodes").fetchone()[0]
    edge_count = conn.execute("SELECT COUNT(*) FROM graph_edges").fetchone()[0]
    evidence_count = conn.execute("SELECT COUNT(*) FROM edge_evidence").fetchone()[0]
    decision_count = conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0]
    ver_count = conn.execute("SELECT COUNT(*) FROM statutory_versions").fetchone()[0]
    return HealthResponse(
        status="ok",
        bind_host="127.0.0.1",
        node_count=node_count,
        edge_count=edge_count,
        evidence_count=evidence_count,
        decision_count=decision_count,
        statutory_version_count=ver_count,
    )


@router.get("/search", response_model=SearchResponse)
def search_entities(
    q: str = Query(default="", max_length=200),
    node_type: Optional[NodeType] = Query(default=None),
    archive: str = Query(default="ALL", pattern="^(ALL|MAIN_ARCHIVE|HISTORICAL_ARCHIVE)$"),
    limit: int = Query(default=25, ge=1, le=100),
    conn: sqlite3.Connection = Depends(get_db),
) -> SearchResponse:
    graph = KnowledgeGraphEngine(conn)
    node_types = [node_type] if node_type else None
    matched_nodes = graph.search_nodes(query=q, node_types=node_types, limit=limit)

    fts_scores: dict[str, tuple[str, float]] = {}
    if q.strip():
        try:
            for hit in Fts5SearchEngine(conn).search(q.strip(), limit=limit):
                fts_scores[hit.doc_id] = (hit.snippet, hit.bm25_score)
        except sqlite3.OperationalError:
            # Handle FTS5 syntax edge characters gracefully
            pass

    items: List[SearchResultItem] = []
    seen_ids: set[str] = set()

    for n in matched_nodes:
        seen_ids.add(n.id)
        props = n.properties or {}
        is_hist_law = bool(props.get("is_historical_statute")) or props.get("applicability_status") in {
            "REPEALED",
            "HISTORICAL_SUPERSEDED",
        }
        bucket = (
            "HISTORICAL_ARCHIVE"
            if n.node_type in (NodeType.ACT, NodeType.SECTION, NodeType.SUBSECTION, NodeType.AMENDMENT) and is_hist_law
            else "MAIN_ARCHIVE"
        )
        # Judgments ALWAYS remain in MAIN_ARCHIVE even if they applied an older law (HIST-01)
        if n.node_type == NodeType.JUDGMENT:
            bucket = "MAIN_ARCHIVE"

        if archive != "ALL" and bucket != archive:
            continue

        snip, score = fts_scores.get(n.id, (None, None))
        items.append(
            SearchResultItem(
                id=n.id,
                node_type=n.node_type,
                label=n.label,
                canonical_urn=n.canonical_urn,
                snippet=snip,
                bm25_score=score,
                archive_bucket=bucket,
                has_historical_law_indicator=bool(props.get("applied_historical_law", False) or is_hist_law),
            )
        )

    return SearchResponse(query=q, total=len(items), items=items[:limit])


@router.get("/graph/neighborhood/{node_id}", response_model=NeighborhoodResponse)
def get_neighborhood(
    node_id: str = ApiPath(..., min_length=1, max_length=256),
    depth: int = Query(default=1, ge=1, le=3),
    limit: int = Query(default=100, ge=1, le=200),
    node_types: Optional[List[NodeType]] = Query(default=None),
    edge_types: Optional[List[EdgeType]] = Query(default=None),
    jurisdiction: Optional[str] = Query(default=None, max_length=64),
    court: Optional[str] = Query(default=None, max_length=128),
    date_from: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    date_to: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    verification_statuses: Optional[List[EffectiveVerificationStatus]] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_db),
) -> NeighborhoodResponse:
    safe_id = _validate_safe_id(node_id, "node_id")
    graph = KnowledgeGraphEngine(conn)
    if not graph.get_node(safe_id):
        raise HTTPException(status_code=404, detail=f"Node '{safe_id}' not found")

    res = graph.get_neighborhood(
        center_node_id=safe_id,
        depth=depth,
        limit=limit,
        node_types=node_types,
        edge_types=edge_types,
        jurisdiction=jurisdiction,
        court=court,
        date_from=date_from,
        date_to=date_to,
        verification_statuses=verification_statuses,
    )
    return NeighborhoodResponse(
        center_node_id=res.center_node_id,
        depth=res.depth,
        limit=res.limit,
        truncated=res.truncated,
        nodes=res.nodes,
        edges=res.edges,
    )


@router.get("/nodes/{node_id}", response_model=NodeDetailResponse)
def get_node_detail(
    node_id: str = ApiPath(..., min_length=1, max_length=256),
    conn: sqlite3.Connection = Depends(get_db),
) -> NodeDetailResponse:
    safe_id = _validate_safe_id(node_id, "node_id")
    graph = KnowledgeGraphEngine(conn)
    node = graph.get_node(safe_id)
    if not node:
        raise HTTPException(status_code=404, detail=f"Node '{safe_id}' not found")

    aliases = [
        a.model_dump()
        for a in CitationAliasRepository(conn).get_by_decision(safe_id)
    ]
    decision_row = DecisionRepository(conn).get_by_id(safe_id)
    prov_sha = decision_row["sha256"] if decision_row else node.properties.get("sha256")

    versions: List[StatutoryVersionSummary] = []
    if node.canonical_urn:
        for v in StatutoryVersionRepository(conn).get_by_section(node.canonical_urn):
            versions.append(
                StatutoryVersionSummary(
                    version_number=v.version_number,
                    valid_from=v.valid_from.isoformat(),
                    valid_to=v.valid_to.isoformat() if v.valid_to else None,
                    status=v.status.value,
                    text=v.text,
                )
            )

    edge_count = conn.execute(
        "SELECT COUNT(*) FROM graph_edges WHERE source_id = ? OR target_id = ?",
        (safe_id, safe_id),
    ).fetchone()[0]

    props = node.properties or {}
    applied_hist = bool(props.get("applied_historical_law", False))
    is_hist_statute = bool(props.get("is_historical_statute", False)) or any(
        v.status in ("SUPERSEDED", "REPEALED") for v in versions
    )
    bucket = (
        "HISTORICAL_ARCHIVE"
        if node.node_type in (NodeType.ACT, NodeType.SECTION, NodeType.SUBSECTION, NodeType.AMENDMENT) and is_hist_statute
        else "MAIN_ARCHIVE"
    )
    if node.node_type == NodeType.JUDGMENT:
        bucket = "MAIN_ARCHIVE"

    hist_note = props.get("historical_law_note")
    if applied_hist and not hist_note:
        hist_note = "This judgment applied a statutory provision that has since been amended or repealed; its independent precedential status remains intact."

    return NodeDetailResponse(
        node=node,
        archive_bucket=bucket,
        has_historical_law_indicator=applied_hist or is_hist_statute,
        historical_law_note=hist_note,
        citation_aliases=aliases,
        provenance_sha256=prov_sha,
        statutory_versions=versions,
        connected_edge_count=edge_count,
    )


@router.get("/edges/{edge_id}/evidence", response_model=EdgeEvidenceResponse)
def get_edge_evidence(
    edge_id: str = ApiPath(..., min_length=1, max_length=256),
    conn: sqlite3.Connection = Depends(get_db),
) -> EdgeEvidenceResponse:
    safe_id = _validate_safe_id(edge_id, "edge_id")
    graph = KnowledgeGraphEngine(conn)
    edge_row = graph.get_edge_by_id(safe_id)
    if not edge_row:
        raise HTTPException(status_code=404, detail=f"Edge '{safe_id}' not found")

    summary = graph.get_edge_verification_summary(safe_id)
    evidence = graph.get_edge_evidence(safe_id)
    return EdgeEvidenceResponse(
        edge_id=safe_id,
        source_id=edge_row["source_id"],
        target_id=edge_row["target_id"],
        edge_type=EdgeType(edge_row["edge_type"]),
        treatment=edge_row["treatment"],
        effective_status=summary.effective_status,
        verified_count=summary.verified_count,
        unverified_count=summary.unverified_count,
        ambiguous_count=summary.ambiguous_count,
        awaiting_review_count=summary.awaiting_review_count,
        evidence=evidence,
    )


@router.get("/documents/{sha256}/provenance", response_model=DocumentProvenanceResponse)
def get_document_provenance(
    sha256: str = ApiPath(..., min_length=64, max_length=64),
    conn: sqlite3.Connection = Depends(get_db),
) -> DocumentProvenanceResponse:
    if not _RE_SHA256.match(sha256):
        raise HTTPException(status_code=422, detail="Invalid SHA-256 hex digest")

    content = ContentObjectRepository(conn).get_by_sha256(sha256.lower())
    if not content:
        raise HTTPException(status_code=404, detail="Content object not found")

    acqs = [a.model_dump() for a in AcquisitionRepository(conn).get_by_sha256(sha256.lower())]
    return DocumentProvenanceResponse(
        sha256=content.sha256,
        file_size_bytes=content.file_size_bytes,
        mime_type=content.mime_type,
        vault_relative_path=content.vault_relative_path,
        integrity_verified_at=content.integrity_verified_at,
        acquisitions=acqs,
    )
