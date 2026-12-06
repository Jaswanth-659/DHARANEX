"""Unit tests for Typed SQLite Knowledge Graph and Bounded Recursive CTEs (GRAPH-01, GRAPH-02)."""

from pathlib import Path
import pytest

from dharanex.core.provenance import JudicialTreatmentType
from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import EdgeType, GraphEdge, GraphNode, NodeType
from dharanex.storage.db import get_database_connection, initialize_schema
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_typed_graph_and_bounded_recursive_cte(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """Models typed legal entities/edges and traverses precedent trees with cycle prevention."""
    conn = get_database_connection(tmp_path / "graph.db")
    initialize_schema(conn)

    try:
        graph = KnowledgeGraphEngine(conn)

        # Create typed nodes
        graph.upsert_node(GraphNode(id="court:sci", node_type=NodeType.COURT, label="Supreme Court of India"))
        graph.upsert_node(GraphNode(id="judge:sharma", node_type=NodeType.JUDGE, label="Justice A.K. Sharma"))
        graph.upsert_node(GraphNode(id="j:2024_1", node_type=NodeType.JUDGMENT, label="2024 INSC 123"))
        graph.upsert_node(GraphNode(id="j:2015_1", node_type=NodeType.JUDGMENT, label="(2015) 3 SCC 49"))
        graph.upsert_node(GraphNode(id="j:1973_1", node_type=NodeType.JUDGMENT, label="(1973) 4 SCC 225"))
        graph.upsert_node(GraphNode(id="sec:1996_26_s34", node_type=NodeType.SECTION, label="Section 34, Act 26 of 1996"))

        # Add typed edges
        graph.upsert_edge(GraphEdge(source_id="j:2024_1", target_id="judge:sharma", edge_type=EdgeType.DECIDED_BY))
        graph.upsert_edge(GraphEdge(source_id="j:2024_1", target_id="sec:1996_26_s34", edge_type=EdgeType.INTERPRETS))
        graph.upsert_edge(
            GraphEdge(
                source_id="j:2024_1",
                target_id="j:2015_1",
                edge_type=EdgeType.CITES,
                treatment=JudicialTreatmentType.AFFIRMED,
            )
        )
        graph.upsert_edge(
            GraphEdge(
                source_id="j:2015_1",
                target_id="j:1973_1",
                edge_type=EdgeType.CITES,
                treatment=JudicialTreatmentType.DISTINGUISHED,
            )
        )
        # Introduce a cycle to verify cycle-safe bounded traversal
        graph.upsert_edge(GraphEdge(source_id="j:1973_1", target_id="j:2024_1", edge_type=EdgeType.CITES))

        # Bounded recursive traversal from j:2024_1
        paths_depth_1 = graph.traverse_outgoing("j:2024_1", edge_types=[EdgeType.CITES], max_depth=1)
        assert {p.target_id for p in paths_depth_1} == {"j:2015_1"}

        paths_depth_2 = graph.traverse_outgoing("j:2024_1", edge_types=[EdgeType.CITES], max_depth=2)
        assert {p.target_id for p in paths_depth_2} == {"j:2015_1", "j:1973_1"}

        # Even with max_depth=5 and cycle present, traversal terminates cleanly without infinite loop
        paths_depth_5 = graph.traverse_outgoing("j:2024_1", edge_types=[EdgeType.CITES], max_depth=5)
        assert len(paths_depth_5) >= 2
    finally:
        conn.close()
