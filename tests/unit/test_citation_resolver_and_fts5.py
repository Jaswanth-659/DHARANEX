"""Unit tests for CitationExtractor/Resolver (CITE-01, CITE-02) and FTS5 BM25 Search (SEARCH-01)."""

from pathlib import Path
import pytest

from dharanex.core.provenance import JudicialTreatmentType
from dharanex.graph.citation_resolver import CitationExtractor
from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import EdgeType, GraphNode, NodeType
from dharanex.search.fts5 import Fts5SearchEngine
from dharanex.storage.db import get_database_connection, initialize_schema
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_citation_extractor_and_treatment_classification(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """Extracts case/statute citations, classifies treatment, and links into graph_edges."""
    conn = get_database_connection(tmp_path / "cite.db")
    initialize_schema(conn)

    try:
        graph = KnowledgeGraphEngine(conn)
        graph.upsert_node(GraphNode(id="j:2024_1", node_type=NodeType.JUDGMENT, label="2024 INSC 123"))
        graph.upsert_node(GraphNode(id="j:2015_49", node_type=NodeType.JUDGMENT, label="(2015) 3 SCC 49"))
        graph.upsert_node(GraphNode(id="j:1999_1", node_type=NodeType.JUDGMENT, label="AIR 1999 SC 500"))
        graph.upsert_node(GraphNode(id="sec:1996_26_s34", node_type=NodeType.SECTION, label="Section 34, Act 26 of 1996"))

        text = (
            "1. Following and affirming (2015) 3 SCC 49, we hold that Section 34 of the Arbitration and Conciliation Act, 1996 applies.\n"
            "2. However, the decision in AIR 1999 SC 500 is hereby overruled as no longer good law."
        )

        extractor = CitationExtractor(conn)
        extracted = extractor.extract_and_link(
            source_node_id="j:2024_1",
            text=text,
            known_targets={
                "(2015) 3 SCC 49": "j:2015_49",
                "AIR 1999 SC 500": "j:1999_1",
                "Section 34 of the Arbitration and Conciliation Act, 1996": "sec:1996_26_s34",
            },
        )

        treatments_by_target = {e.target_id: e.treatment for e in extracted}
        assert treatments_by_target["j:2015_49"] == JudicialTreatmentType.AFFIRMED
        assert treatments_by_target["j:1999_1"] == JudicialTreatmentType.OVERRULED

        walks = graph.traverse_outgoing("j:2024_1", edge_types=[EdgeType.CITES, EdgeType.INTERPRETS], max_depth=1)
        assert {w.target_id for w in walks} == {"j:2015_49", "j:1999_1", "sec:1996_26_s34"}
    finally:
        conn.close()


def test_fts5_bm25_offline_search(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """Indexes judgments and statutory sections in SQLite FTS5 and ranks via BM25 offline."""
    conn = get_database_connection(tmp_path / "search.db")
    initialize_schema(conn)

    try:
        search = Fts5SearchEngine(conn)
        search.index_document(
            doc_id="j:2024_1",
            doc_type="JUDGMENT",
            title="ABC Pvt Ltd v Union of India (2024 INSC 123)",
            body="Patent illegality under Section 34 of the Arbitration and Conciliation Act, 1996.",
            canonical_urn="dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1",
        )
        search.index_document(
            doc_id="sec:1996_26_s34",
            doc_type="SECTION",
            title="Section 34 - Application for setting aside arbitral award",
            body="Recourse to a Court against an arbitral award may be made only by an application for setting aside such award.",
            canonical_urn="dhnx:in:act:central:1996:26:s34",
        )
        search.index_document(
            doc_id="j:other",
            doc_type="JUDGMENT",
            title="Criminal Appeal 99 of 2023",
            body="Bail granted under Section 439 CrPC in a criminal matter.",
            canonical_urn="dhnx:in:decision:sci:crl_a_99_2023:2023-05-10:order:1",
        )

        results = search.search("arbitral award setting aside", limit=5)
        assert len(results) >= 1
        assert results[0].doc_id == "sec:1996_26_s34"
        assert results[0].bm25_score < 0  # SQLite BM25 returns negative scores (more negative = better match)

        judgment_only = search.search("patent illegality", doc_type="JUDGMENT")
        assert len(judgment_only) == 1
        assert judgment_only[0].doc_id == "j:2024_1"
    finally:
        conn.close()
