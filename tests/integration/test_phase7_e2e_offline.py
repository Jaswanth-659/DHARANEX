"""End-to-End Full-Stack Offline Acceptance Test for Phase 7 (GRAPH-03, API-01, UI-01, UI-02, HIST-01/02)."""

import asyncio
from datetime import date
from pathlib import Path
import httpx
import pytest

from dharanex.api.app import create_app
from dharanex.collectors.base import CollectionRequest
from dharanex.collectors.pipeline import AcquisitionPipeline
from dharanex.collectors.sci_scr import SciScrCollector
from dharanex.core.airgap import verify_import_boundaries
from dharanex.core.identity import derive_entity_uuid, generate_internal_decision_urn
from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import (
    EdgeEvidenceRecord,
    EdgeType,
    EvidenceVerificationStatus,
    GraphEdge,
    GraphNode,
    NodeType,
)
from dharanex.parsers.pdf_judgment import PdfJudgmentExtractor
from dharanex.search.fts5 import Fts5SearchEngine
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.temporal.resolver import TemporalResolver
from dharanex.vault.manager import VaultManager
from tests.fixtures.airgap import enforce_air_gap_allow_loopback  # noqa: F401
from tests.unit.test_pdf_judgment_parser import _build_minimal_pdf


def test_phase7_end_to_end_backend_api_and_static_frontend_offline(
    tmp_path: Path, enforce_air_gap_allow_loopback  # noqa: F811
):
    """Full flow: Acquisition -> Vault -> Extraction -> Graph + 1:N Evidence -> FastAPI -> Offline Frontend Dist."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    conn = get_database_connection(tmp_path / "p7_e2e.db")
    initialize_schema(conn)

    sample_pdf = tmp_path / "judgment.pdf"
    sample_pdf.write_bytes(
        _build_minimal_pdf([
            "IN THE SUPREME COURT OF INDIA",
            "2024 INSC 123",
            "Civil Appeal No. 1234 of 2020",
            "1. Section 34 of the Arbitration and Conciliation Act, 1996 applies.",
        ])
    )

    try:
        # 1. Ingest into Vault & SQLite
        res = AcquisitionPipeline(vault=vault, db_conn=conn).ingest(
            SciScrCollector(),
            CollectionRequest(
                jurisdiction="sci",
                local_file_path=sample_pdf,
                doc_type="judgment",
                year=2024,
            ),
        )[0]
        sha = res.content_object.sha256

        # 2. Extract & register canonical graph nodes + 1:N edge evidence
        urn = generate_internal_decision_urn("sci", "ca_1234_2020", "2024-01-15", "judgment", 1)
        j_id = derive_entity_uuid(urn)
        extracted = PdfJudgmentExtractor().extract_judgment(
            vault.retrieve_content_object(res.content_object.vault_path),
            container_urn=urn,
        )

        sec_urn = "dhnx:in:act:central:1996:26:s34"
        graph = KnowledgeGraphEngine(conn)
        graph.upsert_node(
            GraphNode(
                id=j_id,
                node_type=NodeType.JUDGMENT,
                label="2024 INSC 123",
                canonical_urn=urn,
                properties={"jurisdiction": "sci", "decision_date": "2024-01-15", "sha256": sha},
            )
        )
        graph.upsert_node(
            GraphNode(
                id=sec_urn,
                node_type=NodeType.SECTION,
                label="Section 34, Act 26 of 1996",
                canonical_urn=sec_urn,
                properties={"jurisdiction": "central", "is_historical_statute": False},
            )
        )
        TemporalResolver(conn).register_initial_version(
            section_urn=sec_urn,
            act_urn="dhnx:in:act:central:1996:26",
            effective_date=date(1996, 8, 22),
            text="Application for setting aside arbitral award.",
        )

        edge = GraphEdge(id="e-e2e-1", source_id=j_id, target_id=sec_urn, edge_type=EdgeType.INTERPRETS)
        graph.upsert_edge(edge)
        graph.add_edge_evidence(
            EdgeEvidenceRecord(
                id="ev-e2e-1",
                edge_id="e-e2e-1",
                source_paragraph="p1",
                relevant_passage=extracted.paragraphs[0].text,
                extraction_method="RULE_BASED",
                extractor_version="0.1.0",
                confidence=0.95,
                verification_status=EvidenceVerificationStatus.VERIFIED,
                applicable_date="2024-01-15",
                jurisdiction="sci",
                source_sha256=sha,
            )
        )
        Fts5SearchEngine(conn).index_document(
            doc_id=j_id,
            doc_type="JUDGMENT",
            title="2024 INSC 123",
            body=extracted.raw_full_text,
            canonical_urn=urn,
        )

        # 3. Verify FastAPI serves API + built frontend/dist offline
        dist_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"
        app = create_app(db_conn=conn, frontend_dist_dir=dist_dir)

        async def _verify_api():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://127.0.0.1:8765",
            ) as ac:
                r_h = await ac.get("/api/health")
                assert r_h.status_code == 200
                assert r_h.json()["node_count"] == 2

                r_s = await ac.get("/api/search", params={"q": "2024 INSC 123"})
                assert r_s.status_code == 200
                assert r_s.json()["items"][0]["id"] == j_id

                r_n = await ac.get(f"/api/graph/neighborhood/{j_id}", params={"depth": 1})
                assert r_n.status_code == 200
                assert len(r_n.json()["edges"]) == 1

                r_ev = await ac.get("/api/edges/e-e2e-1/evidence")
                assert r_ev.status_code == 200
                assert r_ev.json()["effective_status"] == "VERIFIED_ONLY"

                r_p = await ac.get(f"/api/documents/{sha}/provenance")
                assert r_p.status_code == 200
                assert r_p.json()["sha256"] == sha

                # Verify built offline frontend HTML is served and has zero external CDNs
                if (dist_dir / "index.html").is_file():
                    r_ui = await ac.get("/")
                    assert r_ui.status_code == 200
                    html = r_ui.text.lower()
                    assert "dharanex" in html
                    assert "https://" not in html and "http://" not in html

        asyncio.run(_verify_api())

        package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
        assert verify_import_boundaries(package_root) == []
    finally:
        conn.close()
