"""Phase 6 Acceptance Test — SLICE-01: Authentic Supreme Court Judgment Vertical Slice.

Requires authentic Supreme Court judgment PDF at:
  tests/fixtures/legal_corpus/sci_judgment.pdf
"""

from pathlib import Path
import pytest

from dharanex.collectors.base import CollectionRequest
from dharanex.collectors.pipeline import AcquisitionPipeline
from dharanex.collectors.sci_scr import SciScrCollector
from dharanex.core.airgap import verify_import_boundaries
from dharanex.core.identity import derive_entity_uuid, generate_internal_decision_urn
from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import EdgeType, GraphEdge, GraphNode, NodeType
from dharanex.parsers.ocr import TesseractOcrEngine
from dharanex.parsers.pdf_judgment import PdfJudgmentExtractor
from dharanex.search.fts5 import Fts5SearchEngine
from dharanex.storage.backup import BackupManager
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.vault.audit import run_vault_audit
from dharanex.vault.manager import VaultManager
from tests.fixtures.airgap import enforce_air_gap  # noqa: F811, F401

CORPUS_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "legal_corpus"
SCI_PDF_PATH = CORPUS_DIR / "sci_judgment.pdf"


def test_phase6_sci_judgment_vertical_slice_offline(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """SLICE-01: Authentic SCI judgment end-to-end offline pipeline + backup/restore."""
    if not SCI_PDF_PATH.is_file():
        pytest.fail(
            f"Authentic Supreme Court judgment PDF missing at {SCI_PDF_PATH}. "
            "Place an authentic SCI judgment PDF there (Option A MANUAL_IMPORT) before running SLICE-01."
        )

    vault_dir = tmp_path / "vault"
    db_path = tmp_path / "dharanex_sci.db"
    vault = VaultManager(base_dir=vault_dir)
    conn = get_database_connection(db_path)
    initialize_schema(conn)

    try:
        # 1. Acquire via MANUAL_IMPORT
        pipeline = AcquisitionPipeline(vault=vault, db_conn=conn)
        res = pipeline.ingest(
            SciScrCollector(),
            CollectionRequest(
                jurisdiction="sci",
                local_file_path=SCI_PDF_PATH,
                doc_type="judgment",
                year=2024,
            ),
        )[0]
        assert res.acquisition_record.collection_method == "MANUAL_IMPORT"

        # 2. Retrieve & verify SHA-256 from vault
        raw_bytes = vault.retrieve_content_object(res.content_object.vault_path)
        assert len(raw_bytes) > 0

        # 3. Extract offline (digital PDF or automatic Tesseract OCR fallback)
        urn = generate_internal_decision_urn("sci", "sci_slice_01", "2024-01-01", "judgment", 1)
        node_id = derive_entity_uuid(urn)
        extracted = PdfJudgmentExtractor(ocr_engine=TesseractOcrEngine()).extract_judgment(
            raw_bytes, container_urn=urn
        )
        assert len(extracted.raw_full_text.strip()) > 100
        assert len(extracted.paragraphs) >= 1

        # 4. Graph & FTS5 indexing
        graph = KnowledgeGraphEngine(conn)
        graph.upsert_node(GraphNode(id="court:sci", node_type=NodeType.COURT, label="Supreme Court of India"))
        graph.upsert_node(
            GraphNode(
                id=node_id,
                node_type=NodeType.JUDGMENT,
                label=extracted.case_title or "Supreme Court Judgment (SLICE-01)",
                canonical_urn=urn,
            )
        )
        graph.upsert_edge(GraphEdge(source_id=node_id, target_id="court:sci", edge_type=EdgeType.DECIDED_BY))

        search = Fts5SearchEngine(conn)
        search.index_document(
            doc_id=node_id,
            doc_type="JUDGMENT",
            title=extracted.case_title or "Supreme Court Judgment",
            body=extracted.raw_full_text,
            canonical_urn=urn,
        )
        # Search for a word present in the extracted text
        first_word = next(w for w in extracted.raw_full_text.split() if len(w) > 4 and w.isalpha())
        assert len(search.search(first_word)) >= 1

        # 5. Vault audit
        audit = run_vault_audit(vault_dir)
        assert audit.total_compromised_files == 0
        assert audit.issues == []
    finally:
        conn.close()

    # 6. Backup & Restore verification
    backup_dir = tmp_path / "backups" / "sci_slice"
    mgr = BackupManager()
    manifest = mgr.create_backup(db_path=db_path, vault_dir=vault_dir, backup_dir=backup_dir)
    assert manifest.completed is True

    restore_res = mgr.restore_backup(
        backup_dir=backup_dir,
        target_db_path=tmp_path / "restored" / "dharanex_sci.db",
        target_vault_dir=tmp_path / "restored" / "vault",
        staging_root=tmp_path / "restore_stage",
    )
    assert restore_res.verified is True

    package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
    assert verify_import_boundaries(package_root) == []
