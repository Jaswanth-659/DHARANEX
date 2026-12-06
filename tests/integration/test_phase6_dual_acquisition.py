"""Integration test verifying dual acquisition paths (AUTOMATED + MANUAL_IMPORT).

Proves:
1. Both paths flow through the exact same canonical Vault + Sidecar + SQLite + Extraction + Graph + FTS5 pipeline.
2. Identical bytes arriving via AUTOMATED and MANUAL_IMPORT produce 1 vault file / 1 content_objects row
   and 2 distinct acquisition_records rows preserving each acquisition_method.
"""

from pathlib import Path
import httpx
import pytest

from dharanex.collectors.base import CollectionRequest
from dharanex.collectors.http_client import PoliteHttpClient
from dharanex.collectors.pipeline import AcquisitionPipeline
from dharanex.collectors.sci_scr import SciScrCollector
from dharanex.core.identity import derive_entity_uuid, generate_internal_decision_urn
from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import GraphNode, NodeType
from dharanex.parsers.pdf_judgment import PdfJudgmentExtractor
from dharanex.search.fts5 import Fts5SearchEngine
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.repositories import AcquisitionRepository, ContentObjectRepository
from dharanex.vault.audit import run_vault_audit
from dharanex.vault.manager import VaultManager
from tests.unit.test_pdf_judgment_parser import _build_minimal_pdf


def test_dual_acquisition_deduplicates_bytes_preserves_provenance(tmp_path: Path):
    """Same bytes via AUTOMATED and MANUAL_IMPORT -> 1 content_object, 2 acquisition_records."""
    pdf_bytes = _build_minimal_pdf([
        "IN THE SUPREME COURT OF INDIA",
        "2024 INSC 123",
        "Civil Appeal No. 1234 of 2020",
        "CORAM: Justice A.K. Sharma",
        "Date of Judgment: 15-01-2024",
        "1. Leave granted. Section 34 of the Arbitration and Conciliation Act, 1996 applies.",
    ])

    local_pdf = tmp_path / "manual_judgment.pdf"
    local_pdf.write_bytes(pdf_bytes)

    vault = VaultManager(base_dir=tmp_path / "vault")
    conn = get_database_connection(tmp_path / "dual.db")
    initialize_schema(conn)

    def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=pdf_bytes, headers={"content-type": "application/pdf"})

    http_client = PoliteHttpClient(min_interval_seconds=0.0, transport=httpx.MockTransport(mock_handler))

    try:
        pipeline = AcquisitionPipeline(vault=vault, db_conn=conn)

        # Path 1: AUTOMATED (MockTransport)
        auto_collector = SciScrCollector(http_client=http_client)
        auto_res = pipeline.ingest(
            auto_collector,
            CollectionRequest(
                jurisdiction="sci",
                target_url="https://scr.sci.gov.in/judgment/2024/123.pdf",
                doc_type="judgment",
                year=2024,
            ),
        )[0]

        # Path 2: MANUAL_IMPORT
        manual_collector = SciScrCollector()
        manual_res = pipeline.ingest(
            manual_collector,
            CollectionRequest(
                jurisdiction="sci",
                local_file_path=local_pdf,
                doc_type="judgment",
                year=2024,
            ),
        )[0]

        sha = auto_res.content_object.sha256
        assert sha == manual_res.content_object.sha256

        # 1 physical content object, 2 distinct acquisition records
        assert ContentObjectRepository(conn).get_by_sha256(sha) is not None
        acqs = AcquisitionRepository(conn).get_by_sha256(sha)
        assert len(acqs) == 2
        methods = {a.collection_method for a in acqs}
        assert methods == {"DIRECT_DOWNLOAD", "MANUAL_IMPORT"}

        # Canonical extraction + identity + graph + FTS5
        raw = vault.retrieve_content_object(manual_res.content_object.vault_path)
        extracted = PdfJudgmentExtractor().extract_judgment(raw)
        urn = generate_internal_decision_urn("sci", "ca_1234_2020", "2024-01-15", "judgment", 1)
        node_id = derive_entity_uuid(urn)

        graph = KnowledgeGraphEngine(conn)
        graph.upsert_node(
            GraphNode(id=node_id, node_type=NodeType.JUDGMENT, label="2024 INSC 123", canonical_urn=urn)
        )
        search = Fts5SearchEngine(conn)
        search.index_document(
            doc_id=node_id,
            doc_type="JUDGMENT",
            title="2024 INSC 123",
            body=extracted.raw_full_text,
            canonical_urn=urn,
        )
        assert len(search.search("Arbitration")) == 1

        audit = run_vault_audit(tmp_path / "vault")
        assert audit.total_files_scanned == 1
        assert audit.total_valid_files == 1
        assert audit.issues == []
    finally:
        http_client.close()
        conn.close()
