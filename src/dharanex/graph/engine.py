"""DHARANEX SQLite Knowledge Graph, 1:N Edge Evidence & Bounded Neighbourhood Engine."""

from __future__ import annotations

from collections import deque
import json
import sqlite3
from typing import Dict, List, Optional, Set

from dharanex.core.provenance import JudicialTreatmentType
from dharanex.graph.models import (
    EdgeEvidenceRecord,
    EdgeType,
    EdgeVerificationSummary,
    EffectiveVerificationStatus,
    EvidenceVerificationStatus,
    GraphEdge,
    GraphNode,
    NeighborhoodEdge,
    NeighborhoodResult,
    NodeType,
    TraversalStep,
)


def _compute_effective_status(
    verified: int,
    unverified: int,
    ambiguous: int,
    awaiting: int,
) -> EffectiveVerificationStatus:
    """Never allow a verified evidence row to mask unverified/ambiguous rows on the same edge."""
    total = verified + unverified + ambiguous + awaiting
    if total == 0:
        return EffectiveVerificationStatus.NO_EVIDENCE
    if verified == total:
        return EffectiveVerificationStatus.VERIFIED_ONLY
    if verified > 0 and (unverified + ambiguous + awaiting) > 0:
        return EffectiveVerificationStatus.MIXED_EVIDENCE
    if ambiguous > 0 and unverified == 0 and awaiting == 0:
        return EffectiveVerificationStatus.AMBIGUOUS
    if unverified > 0 and ambiguous == 0 and awaiting == 0:
        return EffectiveVerificationStatus.UNVERIFIED_AI
    if awaiting > 0 and unverified == 0 and ambiguous == 0:
        return EffectiveVerificationStatus.AWAITING_REVIEW
    return EffectiveVerificationStatus.MIXED_EVIDENCE


class KnowledgeGraphEngine:
    """Manages typed graph nodes/edges, 1:N edge_evidence, and bounded queries in SQLite."""

    MAX_DEPTH = 3
    MAX_LIMIT = 200

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert_node(self, node: GraphNode) -> None:
        query = """
        INSERT INTO graph_nodes (id, node_type, label, canonical_urn, properties_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            node_type = excluded.node_type,
            label = excluded.label,
            canonical_urn = excluded.canonical_urn,
            properties_json = excluded.properties_json;
        """
        self.conn.execute(
            query,
            (
                node.id,
                node.node_type.value,
                node.label,
                node.canonical_urn,
                json.dumps(node.properties),
                node.created_at,
            ),
        )

    def _row_to_node(self, row: sqlite3.Row) -> GraphNode:
        return GraphNode(
            id=row["id"],
            node_type=NodeType(row["node_type"]),
            label=row["label"],
            canonical_urn=row["canonical_urn"],
            properties=json.loads(row["properties_json"]) if row["properties_json"] else {},
            created_at=row["created_at"],
        )

    def get_node(self, node_id: str) -> Optional[GraphNode]:
        row = self.conn.execute("SELECT * FROM graph_nodes WHERE id = ?", (node_id,)).fetchone()
        return self._row_to_node(row) if row else None

    def search_nodes(
        self,
        query: Optional[str] = None,
        node_types: Optional[List[NodeType]] = None,
        limit: int = 50,
    ) -> List[GraphNode]:
        """Search graph nodes by label/URN substring and optional NodeType filter."""
        capped = min(max(limit, 1), self.MAX_LIMIT)
        clauses: List[str] = []
        params: list = []

        if query and query.strip():
            like_val = f"%{query.strip()}%"
            clauses.append("(label LIKE ? OR canonical_urn LIKE ?)")
            params.extend([like_val, like_val])

        if node_types:
            placeholders = ",".join("?" for _ in node_types)
            clauses.append(f"node_type IN ({placeholders})")
            params.extend(nt.value for nt in node_types)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM graph_nodes {where_sql} ORDER BY created_at DESC LIMIT ?"
        params.append(capped)
        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_node(r) for r in rows]

    def upsert_edge(self, edge: GraphEdge) -> None:
        query = """
        INSERT INTO graph_edges (id, source_id, target_id, edge_type, treatment, properties_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_id, target_id, edge_type) DO UPDATE SET
            treatment = excluded.treatment,
            properties_json = excluded.properties_json;
        """
        self.conn.execute(
            query,
            (
                edge.id,
                edge.source_id,
                edge.target_id,
                edge.edge_type.value,
                edge.treatment.value if edge.treatment else None,
                json.dumps(edge.properties),
                edge.created_at,
            ),
        )

    def get_edge_by_id(self, edge_id: str) -> Optional[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM graph_edges WHERE id = ?", (edge_id,)).fetchone()

    def add_edge_evidence(self, record: EdgeEvidenceRecord) -> None:
        query = """
        INSERT INTO edge_evidence (
            id, edge_id, source_paragraph, relevant_passage, extraction_method,
            extractor_version, confidence, verification_status, applicable_date,
            jurisdiction, source_sha256, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            source_paragraph = excluded.source_paragraph,
            relevant_passage = excluded.relevant_passage,
            confidence = excluded.confidence,
            verification_status = excluded.verification_status;
        """
        self.conn.execute(
            query,
            (
                record.id,
                record.edge_id,
                record.source_paragraph,
                record.relevant_passage,
                record.extraction_method,
                record.extractor_version,
                record.confidence,
                record.verification_status.value,
                record.applicable_date,
                record.jurisdiction,
                record.source_sha256,
                record.created_at,
            ),
        )

    def get_edge_evidence(self, edge_id: str) -> List[EdgeEvidenceRecord]:
        rows = self.conn.execute(
            "SELECT * FROM edge_evidence WHERE edge_id = ? ORDER BY created_at ASC",
            (edge_id,),
        ).fetchall()
        return [
            EdgeEvidenceRecord(
                id=r["id"],
                edge_id=r["edge_id"],
                source_paragraph=r["source_paragraph"],
                relevant_passage=r["relevant_passage"],
                extraction_method=r["extraction_method"],
                extractor_version=r["extractor_version"],
                confidence=float(r["confidence"]),
                verification_status=EvidenceVerificationStatus(r["verification_status"]),
                applicable_date=r["applicable_date"],
                jurisdiction=r["jurisdiction"],
                source_sha256=r["source_sha256"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def get_edge_verification_summary(self, edge_id: str) -> EdgeVerificationSummary:
        rows = self.conn.execute(
            "SELECT verification_status, COUNT(*) AS cnt FROM edge_evidence WHERE edge_id = ? GROUP BY verification_status",
            (edge_id,),
        ).fetchall()
        counts = {r["verification_status"]: int(r["cnt"]) for r in rows}
        v = counts.get(EvidenceVerificationStatus.VERIFIED.value, 0)
        u = counts.get(EvidenceVerificationStatus.UNVERIFIED_AI.value, 0)
        a = counts.get(EvidenceVerificationStatus.AMBIGUOUS.value, 0)
        w = counts.get(EvidenceVerificationStatus.AWAITING_REVIEW.value, 0)
        return EdgeVerificationSummary(
            edge_id=edge_id,
            total_evidence=v + u + a + w,
            verified_count=v,
            unverified_count=u,
            ambiguous_count=a,
            awaiting_review_count=w,
            effective_status=_compute_effective_status(v, u, a, w),
        )

    def get_neighborhood(
        self,
        center_node_id: str,
        depth: int = 1,
        limit: int = 100,
        node_types: Optional[List[NodeType]] = None,
        edge_types: Optional[List[EdgeType]] = None,
        jurisdiction: Optional[str] = None,
        court: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        verification_statuses: Optional[List[EffectiveVerificationStatus]] = None,
    ) -> NeighborhoodResult:
        """Bounded, filtered neighbourhood query around center_node_id."""
        if depth < 1 or depth > self.MAX_DEPTH:
            raise ValueError(f"depth must be between 1 and {self.MAX_DEPTH}, got {depth}")
        if limit < 1 or limit > self.MAX_LIMIT:
            raise ValueError(f"limit must be between 1 and {self.MAX_LIMIT}, got {limit}")

        center = self.get_node(center_node_id)
        if not center:
            return NeighborhoodResult(
                center_node_id=center_node_id,
                depth=depth,
                limit=limit,
                nodes=[],
                edges=[],
            )

        allowed_node_types = set(node_types) if node_types else None
        allowed_edge_types = set(edge_types) if edge_types else None
        allowed_verif = set(verification_statuses) if verification_statuses else None

        visited_nodes: Dict[str, GraphNode] = {center.id: center}
        collected_edges: Dict[str, NeighborhoodEdge] = {}
        queue: deque[tuple[str, int]] = deque([(center.id, 0)])
        truncated = False

        def _node_matches_filters(n: GraphNode) -> bool:
            if n.id == center.id:
                return True
            if allowed_node_types and n.node_type not in allowed_node_types:
                return False
            props = n.properties or {}
            if jurisdiction and str(props.get("jurisdiction", "")).lower() != jurisdiction.lower():
                return False
            if court and court.lower() not in str(props.get("court", "")).lower():
                return False
            ndate = props.get("decision_date") or props.get("effective_date")
            if date_from and ndate and str(ndate) < date_from:
                return False
            if date_to and ndate and str(ndate) > date_to:
                return False
            return True

        while queue:
            cur_id, cur_depth = queue.popleft()
            if cur_depth >= depth:
                continue

            edge_rows = self.conn.execute(
                "SELECT * FROM graph_edges WHERE source_id = ? OR target_id = ?",
                (cur_id, cur_id),
            ).fetchall()

            for er in edge_rows:
                et = EdgeType(er["edge_type"])
                if allowed_edge_types and et not in allowed_edge_types:
                    continue

                summary = self.get_edge_verification_summary(er["id"])
                if allowed_verif and summary.effective_status not in allowed_verif:
                    continue

                other_id = er["target_id"] if er["source_id"] == cur_id else er["source_id"]
                other_node = visited_nodes.get(other_id) or self.get_node(other_id)
                if not other_node or not _node_matches_filters(other_node):
                    continue

                if other_id not in visited_nodes:
                    if len(visited_nodes) >= limit:
                        truncated = True
                        continue
                    visited_nodes[other_id] = other_node
                    queue.append((other_id, cur_depth + 1))

                if er["id"] not in collected_edges:
                    collected_edges[er["id"]] = NeighborhoodEdge(
                        id=er["id"],
                        source_id=er["source_id"],
                        target_id=er["target_id"],
                        edge_type=et,
                        treatment=JudicialTreatmentType(er["treatment"]) if er["treatment"] else None,
                        properties=json.loads(er["properties_json"]) if er["properties_json"] else {},
                        verification_summary=summary,
                    )

        return NeighborhoodResult(
            center_node_id=center_node_id,
            depth=depth,
            limit=limit,
            truncated=truncated,
            nodes=list(visited_nodes.values()),
            edges=list(collected_edges.values()),
        )

    def traverse_outgoing(
        self,
        start_node_id: str,
        edge_types: Optional[List[EdgeType]] = None,
        max_depth: int = 3,
    ) -> List[TraversalStep]:
        """Execute a bounded, cycle-safe WITH RECURSIVE CTE traversal from start_node_id."""
        if max_depth < 1:
            return []

        params: list = [start_node_id, f"|{start_node_id}|"]
        edge_filter_sql = ""
        if edge_types:
            placeholders = ",".join("?" for _ in edge_types)
            edge_filter_sql = f" AND e.edge_type IN ({placeholders})"
            edge_vals = [et.value for et in edge_types]
        else:
            edge_vals = []

        sql = f"""
        WITH RECURSIVE graph_walk(source_id, target_id, edge_type, treatment, depth, path) AS (
            SELECT
                e.source_id,
                e.target_id,
                e.edge_type,
                e.treatment,
                1 AS depth,
                ? || e.target_id || '|' AS path
            FROM graph_edges e
            WHERE e.source_id = ? {edge_filter_sql}

            UNION ALL

            SELECT
                e.source_id,
                e.target_id,
                e.edge_type,
                e.treatment,
                gw.depth + 1,
                gw.path || e.target_id || '|'
            FROM graph_edges e
            JOIN graph_walk gw ON e.source_id = gw.target_id
            WHERE gw.depth < ?
              {edge_filter_sql}
              AND instr(gw.path, '|' || e.target_id || '|') = 0
        )
        SELECT source_id, target_id, edge_type, treatment, depth, path
        FROM graph_walk
        ORDER BY depth ASC, target_id ASC;
        """

        query_params = [params[1], params[0]] + edge_vals + [max_depth] + edge_vals
        rows = self.conn.execute(sql, query_params).fetchall()
        return [
            TraversalStep(
                source_id=r["source_id"],
                target_id=r["target_id"],
                edge_type=EdgeType(r["edge_type"]),
                treatment=JudicialTreatmentType(r["treatment"]) if r["treatment"] else None,
                depth=r["depth"],
                path=r["path"],
            )
            for r in rows
        ]
