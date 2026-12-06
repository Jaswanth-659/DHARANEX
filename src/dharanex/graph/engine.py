"""DHARANEX SQLite Knowledge Graph & Bounded Recursive CTE Engine (GRAPH-01, GRAPH-02)."""

from __future__ import annotations

import json
import sqlite3
from typing import List, Optional

from dharanex.core.provenance import JudicialTreatmentType
from dharanex.graph.models import EdgeType, GraphEdge, GraphNode, NodeType, TraversalStep


class KnowledgeGraphEngine:
    """Manages typed graph nodes/edges in SQLite and executes bounded WITH RECURSIVE traversals."""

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

    def get_node(self, node_id: str) -> Optional[GraphNode]:
        row = self.conn.execute("SELECT * FROM graph_nodes WHERE id = ?", (node_id,)).fetchone()
        if not row:
            return None
        return GraphNode(
            id=row["id"],
            node_type=NodeType(row["node_type"]),
            label=row["label"],
            canonical_urn=row["canonical_urn"],
            properties=json.loads(row["properties_json"]) if row["properties_json"] else {},
            created_at=row["created_at"],
        )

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
