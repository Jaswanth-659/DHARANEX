"""Unit tests for extended graph types, 1:N edge_evidence, honest aggregation, and bounded neighbourhood queries (GRAPH-03)."""

from pathlib import Path
import pytest

from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import (
    EdgeEvidenceRecord,
    EdgeType,
    EffectiveVerificationStatus,
    EvidenceVerificationStatus,
    GraphEdge,
    GraphNode,
    NodeType,
)
from dharanex.storage.db import get_database_connection, initialize_schema
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_extended_node_and_edge_types():
    """Supports all required legal entity and relationship types without conflating CITES with FOLLOWS/SUPPORTS."""
    for nt in (
        "JURISDICTION",
        "COURT",
        "JUDGMENT",
        "ACT",
        "SECTION",
        "SUBSECTION",
        "LEGAL_PRINCIPLE",
        "LEGAL_ISSUE",
        "PARAGRAPH",
        "AMENDMENT",
        "PARTY",
        "JUDGE",
    ):
        assert NodeType(nt).value == nt

    for et in (
        "CITES",
        "FOLLOWS",
        "APPLIES",
        "DISTINGUISHES",
        "OVERRULES",
        "REVERSES",
        "AFFIRMS",
        "AMENDS",
        "REPEALS",
        "INTERPRETS",
        "SUPPORTS",
        "CONTRADICTS",
        "CONTAINS",
        "RAISES",
        "DECIDED_BY",
        "PART_OF",
    ):
        assert EdgeType(et).value == et


def test_1n_edge_evidence_and_honest_mixed_aggregation(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """A VERIFIED evidence row must NEVER auto-validate other unverified/ambiguous evidence on the same edge."""
    conn = get_database_connection(tmp_path / "ev.db")
    initialize_schema(conn)

    try:
        graph = KnowledgeGraphEngine(conn)
        graph.upsert_node(GraphNode(id="j:1", node_type=NodeType.JUDGMENT, label="Judgment 1", properties={"jurisdiction": "sci", "decision_date": "2024-01-15"}))
        graph.upsert_node(GraphNode(id="j:2", node_type=NodeType.JUDGMENT, label="Judgment 2", properties={"jurisdiction": "sci", "decision_date": "2015-10-23"}))

        edge = GraphEdge(id="edge-1-2", source_id="j:1", target_id="j:2", edge_type=EdgeType.CITES)
        graph.upsert_edge(edge)

        # Add one VERIFIED evidence and one UNVERIFIED_AI evidence to the same edge
        graph.add_edge_evidence(
            EdgeEvidenceRecord(
                id="ev-verified",
                edge_id="edge-1-2",
                source_paragraph="p12",
                relevant_passage="See Judgment 2 para 5.",
                extraction_method="MANUAL_EDITORIAL",
                extractor_version="1.0.0",
                confidence=1.0,
                verification_status=EvidenceVerificationStatus.VERIFIED,
                applicable_date="2024-01-15",
                jurisdiction="sci",
                source_sha256="a" * 64,
            )
        )
        graph.add_edge_evidence(
            EdgeEvidenceRecord(
                id="ev-ai",
                edge_id="edge-1-2",
                source_paragraph="p14",
                relevant_passage="Possible reliance on Judgment 2.",
                extraction_method="RULE_NLP",
                extractor_version="0.1.0",
                confidence=0.62,
                verification_status=EvidenceVerificationStatus.UNVERIFIED_AI,
                applicable_date="2024-01-15",
                jurisdiction="sci",
                source_sha256="a" * 64,
            )
        )

        evidence_list = graph.get_edge_evidence("edge-1-2")
        assert len(evidence_list) == 2
        statuses = {e.id: e.verification_status for e in evidence_list}
        assert statuses["ev-verified"] == EvidenceVerificationStatus.VERIFIED
        assert statuses["ev-ai"] == EvidenceVerificationStatus.UNVERIFIED_AI

        summary = graph.get_edge_verification_summary("edge-1-2")
        assert summary.total_evidence == 2
        assert summary.verified_count == 1
        assert summary.unverified_count == 1
        assert summary.effective_status == EffectiveVerificationStatus.MIXED_EVIDENCE
    finally:
        conn.close()


def test_bounded_neighborhood_with_filters(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """get_neighborhood enforces depth <= 3, limit <= 200, and supports node/edge/jurisdiction/date/status filters."""
    conn = get_database_connection(tmp_path / "nbr.db")
    initialize_schema(conn)

    try:
        graph = KnowledgeGraphEngine(conn)
        graph.upsert_node(GraphNode(id="center", node_type=NodeType.JUDGMENT, label="Center Judgment", properties={"jurisdiction": "sci", "court": "Supreme Court of India", "decision_date": "2024-05-01"}))
        graph.upsert_node(GraphNode(id="n1", node_type=NodeType.SECTION, label="Section 34", properties={"jurisdiction": "central", "decision_date": "1996-08-22"}))
        graph.upsert_node(GraphNode(id="n2", node_type=NodeType.LEGAL_PRINCIPLE, label="Patent Illegality", properties={"jurisdiction": "sci", "decision_date": "2015-10-23"}))
        graph.upsert_node(GraphNode(id="n3", node_type=NodeType.JUDGMENT, label="Old HC Case", properties={"jurisdiction": "delhi", "court": "Delhi High Court", "decision_date": "2010-01-01"}))

        e1 = GraphEdge(id="e1", source_id="center", target_id="n1", edge_type=EdgeType.INTERPRETS)
        e2 = GraphEdge(id="e2", source_id="n1", target_id="n2", edge_type=EdgeType.RAISES)
        e3 = GraphEdge(id="e3", source_id="center", target_id="n3", edge_type=EdgeType.DISTINGUISHES)
        graph.upsert_edge(e1)
        graph.upsert_edge(e2)
        graph.upsert_edge(e3)

        graph.add_edge_evidence(
            EdgeEvidenceRecord(
                id="ev1",
                edge_id="e1",
                extraction_method="MANUAL_EDITORIAL",
                extractor_version="1.0",
                confidence=1.0,
                verification_status=EvidenceVerificationStatus.VERIFIED,
                jurisdiction="sci",
            )
        )
        graph.add_edge_evidence(
            EdgeEvidenceRecord(
                id="ev3",
                edge_id="e3",
                extraction_method="NLP_DRAFT",
                extractor_version="0.1",
                confidence=0.55,
                verification_status=EvidenceVerificationStatus.UNVERIFIED_AI,
                jurisdiction="delhi",
            )
        )

        # Depth 1 without filters -> center, n1, n3
        res_d1 = graph.get_neighborhood("center", depth=1, limit=50)
        assert {n.id for n in res_d1.nodes} == {"center", "n1", "n3"}
        assert {e.id for e in res_d1.edges} == {"e1", "e3"}

        # Filter by verification status VERIFIED_ONLY -> excludes e3 (UNVERIFIED_AI)
        res_verified = graph.get_neighborhood(
            "center",
            depth=1,
            limit=50,
            verification_statuses=[EffectiveVerificationStatus.VERIFIED_ONLY],
        )
        assert {e.id for e in res_verified.edges} == {"e1"}

        # Depth 2 -> reaches n2
        res_d2 = graph.get_neighborhood("center", depth=2, limit=50)
        assert "n2" in {n.id for n in res_d2.nodes}

        # Reject invalid depth/limit bounds
        with pytest.raises(ValueError, match="depth"):
            graph.get_neighborhood("center", depth=4)
        with pytest.raises(ValueError, match="limit"):
            graph.get_neighborhood("center", limit=500)
    finally:
        conn.close()
