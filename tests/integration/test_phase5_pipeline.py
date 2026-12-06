"""End-to-end integration test for Phase 5: Knowledge Graph, Citation Resolution & FTS5 Search."""

from pathlib import Path
import pytest

from dharanex.core.airgap import verify_import_boundaries
from dharanex.core.provenance import JudicialTreatmentType
from dharanex.graph.citation_resolver import CitationExtractor
from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import EdgeType, GraphEdge, GraphNode, NodeType
from dharanex.search.fts5 import Fts5SearchEngine
from dharanex.storage.db import get_database_connection, initialize_schema
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_phase5_graph_citation_and_fts5_pipeline_offline(
    tmp_path: Path, enforce_air_gap  # noqa: F811
):
    """Verifies typed graph + recursive CTE + citation treatment + FTS5 BM25 search 100% offline."""
    conn = get_database_connection(tmp_path / "phase5.db")
    initialize_schema(conn)

    try:
        graph = KnowledgeGraphEngine(conn)
        search = Fts5SearchEngine(conn)
        extractor = CitationExtractor(conn)

        # Seed nodes
        graph.upsert_node(GraphNode(id="j:2024", node_type=NodeType.JUDGMENT, label="2024 INSC 123"))
        graph.upsert_node(GraphNode(id="j:2015", node_type=NodeType.JUDGMENT, label="(2015) 3 SCC 49"))
        graph.upsert_node(GraphNode(id="j:2003", node_type=NodeType.JUDGMENT, label="(2003) 5 SCC 705"))
        graph.upsert_node(GraphNode(id="sec:34", node_type=NodeType.SECTION, label="Section 34, Act 26 of 1996"))

        # Prior edge from 2015 -> 2003
        graph.upsert_edge(
            GraphEdge(
                source_id="j:2015",
                target_id="j:2003",
                edge_type=EdgeType.CITES,
                treatment=JudicialTreatmentType.DISTINGUISHED,
            )
        )

        # Extract citations from 2024 judgment text
        j2024_text = (
            "1. Following and affirming (2015) 3 SCC 49, patent illegality under "
            "Section 34 of the Arbitration and Conciliation Act, 1996 is strictly construed."
        )
        extractor.extract_and_link(
            source_node_id="j:2024",
            text=j2024_text,
            known_targets={
                "(2015) 3 SCC 49": "j:2015",
                "Section 34 of the Arbitration and Conciliation Act, 1996": "sec:34",
            },
        )

        # Index in FTS5
        search.index_document(
            doc_id="j:2024",
            doc_type="JUDGMENT",
            title="2024 INSC 123",
            body=j2024_text,
            canonical_urn="dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1",
        )

        # Search offline via FTS5 -> traverse precedent tree via recursive CTE
        hits = search.search("patent illegality", limit=5)
        assert len(hits) == 1
        assert hits[0].doc_id == "j:2024"

        precedent_tree = graph.traverse_outgoing(hits[0].doc_id, edge_types=[EdgeType.CITES], max_depth=2)
        assert [(s.target_id, s.depth, s.treatment) for s in precedent_tree] == [
            ("j:2015", 1, JudicialTreatmentType.AFFIRMED),
            ("j:2003", 2, JudicialTreatmentType.DISTINGUISHED),
        ]

        package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
        assert verify_import_boundaries(package_root) == []
    finally:
        conn.close()
