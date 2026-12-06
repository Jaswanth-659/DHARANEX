"""Integration tests for hardened local-only FastAPI backend (API-01, HIST-01, HIST-02)."""

import asyncio
from datetime import date, datetime, timezone
from pathlib import Path
import httpx
import pytest

from dharanex.api.app import (
    ALLOWED_FRONTEND_ORIGINS,
    LOCALHOST_BIND_HOST,
    create_app,
    get_uvicorn_config,
)
from dharanex.core.airgap import verify_import_boundaries
from dharanex.core.provenance import AcquisitionRecord, ContentObjectRecord, SourceTier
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
from dharanex.search.fts5 import Fts5SearchEngine
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.repositories import AcquisitionRepository, ContentObjectRepository
from dharanex.temporal.resolver import TemporalResolver
from tests.fixtures.airgap import enforce_air_gap_allow_loopback  # noqa: F401


@pytest.fixture
def api_client(tmp_path: Path):
    conn = get_database_connection(tmp_path / "api_test.db")
    initialize_schema(conn)

    sha = "c" * 64
    now_iso = datetime.now(timezone.utc).isoformat()
    ContentObjectRepository(conn).upsert(
        ContentObjectRecord(
            sha256=sha,
            file_size_bytes=4096,
            mime_type="application/pdf",
            vault_relative_path="sci/judgment/2026/cc/ccc.pdf",
            integrity_verified_at=now_iso,
            created_at=now_iso,
        )
    )
    AcquisitionRepository(conn).insert(
        AcquisitionRecord(
            id="acq-api-1",
            sha256=sha,
            source_url="https://scr.sci.gov.in/test.pdf",
            acquisition_timestamp=now_iso,
            collector_name="sci_scr_collector",
            collector_version="0.1.0",
            collection_method="HUMAN_ASSISTED_BROWSER_DOWNLOAD",
            source_tier=SourceTier.OFFICIAL_PRIMARY,
            license_type="OGDL_INDIA",
        )
    )

    graph = KnowledgeGraphEngine(conn)
    graph.upsert_node(
        GraphNode(
            id="j:sci_1",
            node_type=NodeType.JUDGMENT,
            label="2026 INSC 1188",
            canonical_urn="dhnx:in:decision:sci:crl_a_5176_2026:2026-11-02:judgment:1",
            properties={
                "jurisdiction": "sci",
                "court": "Supreme Court of India",
                "decision_date": "2026-11-02",
                "applied_historical_law": True,
                "sha256": sha,
            },
        )
    )
    graph.upsert_node(
        GraphNode(
            id="sec:old_ipc",
            node_type=NodeType.SECTION,
            label="IPC Section 420 (Historical)",
            canonical_urn="dhnx:in:act:central:1860:45:s420",
            properties={
                "jurisdiction": "central",
                "is_historical_statute": True,
                "applicability_status": "REPEALED",
            },
        )
    )
    TemporalResolver(conn).register_initial_version(
        section_urn="dhnx:in:act:central:1860:45:s420",
        act_urn="dhnx:in:act:central:1860:45",
        effective_date=date(1862, 1, 1),
        text="Cheating and dishonestly inducing delivery of property.",
    )

    edge = GraphEdge(
        id="edge-sci-ipc",
        source_id="j:sci_1",
        target_id="sec:old_ipc",
        edge_type=EdgeType.INTERPRETS,
    )
    graph.upsert_edge(edge)
    graph.add_edge_evidence(
        EdgeEvidenceRecord(
            id="ev-1",
            edge_id="edge-sci-ipc",
            source_paragraph="p12",
            relevant_passage="Applied IPC s. 420 prior to BNS commencement.",
            extraction_method="MANUAL_EDITORIAL",
            extractor_version="1.0",
            confidence=1.0,
            verification_status=EvidenceVerificationStatus.VERIFIED,
            applicable_date="2026-11-02",
            jurisdiction="sci",
            source_sha256=sha,
        )
    )
    graph.add_edge_evidence(
        EdgeEvidenceRecord(
            id="ev-2",
            edge_id="edge-sci-ipc",
            source_paragraph="p14",
            relevant_passage="AI candidate cross-reference.",
            extraction_method="NLP_DRAFT",
            extractor_version="0.1",
            confidence=0.6,
            verification_status=EvidenceVerificationStatus.UNVERIFIED_AI,
            jurisdiction="sci",
            source_sha256=sha,
        )
    )

    Fts5SearchEngine(conn).index_document(
        doc_id="j:sci_1",
        doc_type="JUDGMENT",
        title="2026 INSC 1188",
        body="Judgment interpreting historical IPC Section 420.",
        canonical_urn="dhnx:in:decision:sci:crl_a_5176_2026:2026-11-02:judgment:1",
    )

    app = create_app(db_conn=conn)

    class _SyncAsgiClient:
        def get(self, url: str, params=None, headers=None) -> httpx.Response:
            async def _do():
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://127.0.0.1:8765"
                ) as ac:
                    return await ac.get(url, params=params, headers=headers)

            return asyncio.run(_do())

    yield _SyncAsgiClient()
    conn.close()


def test_uvicorn_launch_config_enforces_loopback(tmp_path: Path):
    """Uvicorn launch config must bind strictly to 127.0.0.1 and reject 0.0.0.0."""
    conn = get_database_connection(tmp_path / "cfg.db")
    initialize_schema(conn)
    try:
        app = create_app(db_conn=conn)
        cfg = get_uvicorn_config(app)
        assert cfg["host"] == "127.0.0.1"
        assert LOCALHOST_BIND_HOST == "127.0.0.1"
        assert "*" not in ALLOWED_FRONTEND_ORIGINS

        with pytest.raises(ValueError, match="127.0.0.1"):
            get_uvicorn_config(app, host="0.0.0.0")
    finally:
        conn.close()


def test_cors_explicit_origins_only(api_client):
    """Explicit localhost origins succeed; arbitrary external origins do not receive allow-origin."""
    r_ok = api_client.get("/api/health", headers={"Origin": "http://127.0.0.1:8765"})
    assert r_ok.status_code == 200
    assert r_ok.headers.get("access-control-allow-origin") == "http://127.0.0.1:8765"

    r_blocked = api_client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert r_blocked.status_code == 200
    assert r_blocked.headers.get("access-control-allow-origin") is None


def test_api_search_archive_buckets_and_historical_indicator(api_client, enforce_air_gap_allow_loopback):  # noqa: F811
    """Judgments stay in MAIN_ARCHIVE with historical-law indicator; repealed statutes surface in HISTORICAL_ARCHIVE."""
    r_main = api_client.get("/api/search", params={"q": "2026 INSC", "archive": "MAIN_ARCHIVE"})
    assert r_main.status_code == 200
    items = r_main.json()["items"]
    assert len(items) == 1
    assert items[0]["archive_bucket"] == "MAIN_ARCHIVE"
    assert items[0]["has_historical_law_indicator"] is True

    r_hist = api_client.get("/api/search", params={"q": "IPC", "archive": "HISTORICAL_ARCHIVE"})
    assert r_hist.status_code == 200
    hist_items = r_hist.json()["items"]
    assert len(hist_items) == 1
    assert hist_items[0]["id"] == "sec:old_ipc"


def test_api_neighborhood_node_edge_evidence_and_provenance(api_client, enforce_air_gap_allow_loopback):  # noqa: F811
    """Verifies bounded neighbourhood, mixed-evidence reporting, node details, and input validation."""
    r_nbr = api_client.get("/api/graph/neighborhood/j:sci_1", params={"depth": 1, "limit": 50})
    assert r_nbr.status_code == 200
    data = r_nbr.json()
    assert len(data["nodes"]) == 2
    assert len(data["edges"]) == 1
    assert data["edges"][0]["verification_summary"]["effective_status"] == EffectiveVerificationStatus.MIXED_EVIDENCE.value

    # Depth > 3 rejected with 422
    assert api_client.get("/api/graph/neighborhood/j:sci_1", params={"depth": 5}).status_code == 422

    # Node detail
    r_node = api_client.get("/api/nodes/j:sci_1")
    assert r_node.status_code == 200
    assert r_node.json()["has_historical_law_indicator"] is True
    assert r_node.json()["archive_bucket"] == "MAIN_ARCHIVE"

    # Edge evidence 1:N
    r_ev = api_client.get("/api/edges/edge-sci-ipc/evidence")
    assert r_ev.status_code == 200
    ev_data = r_ev.json()
    assert ev_data["verified_count"] == 1
    assert ev_data["unverified_count"] == 1
    assert ev_data["effective_status"] == "MIXED_EVIDENCE"
    assert len(ev_data["evidence"]) == 2

    # Provenance lookup & validation
    assert api_client.get("/api/documents/not-a-sha/provenance").status_code == 422
    r_prov = api_client.get(f"/api/documents/{'c' * 64}/provenance")
    assert r_prov.status_code == 200
    assert r_prov.json()["acquisitions"][0]["collection_method"] == "HUMAN_ASSISTED_BROWSER_DOWNLOAD"


def test_api_package_passes_airgap_import_linter():
    """FastAPI package must never import outbound HTTP client libraries."""
    package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
    assert verify_import_boundaries(package_root) == []
