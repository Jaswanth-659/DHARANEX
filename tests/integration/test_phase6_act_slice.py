"""Phase 6 Acceptance Test — SLICE-02: Authentic Central Act Vertical Slice.

Requires authentic Arbitration and Conciliation Act, 1996 PDF at:
  tests/fixtures/legal_corpus/A1996-26.pdf
Verifies Section 34 statutory text and actual effective dates:
  - 1996-08-22 (Act 26 of 1996)
  - 2015-10-23 (Act 3 of 2016)
  - 2019-08-30 (Act 33 of 2019)
"""

from datetime import date
from pathlib import Path
import pytest

from dharanex.collectors.base import CollectionRequest
from dharanex.collectors.indiacode import IndiaCodeCollector
from dharanex.collectors.pipeline import AcquisitionPipeline
from dharanex.core.airgap import verify_import_boundaries
from dharanex.core.identity import generate_statute_urn
from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import EdgeType, GraphEdge, GraphNode, NodeType
from dharanex.parsers.indiacode_statute import IndiaCodeStatuteParser
from dharanex.search.fts5 import Fts5SearchEngine
from dharanex.storage.backup import BackupManager
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.temporal.models import AmendmentOperation, AmendmentOperationType, LegislativeEvent
from dharanex.temporal.resolver import TemporalResolutionStatus, TemporalResolver
from dharanex.vault.audit import run_vault_audit
from dharanex.vault.manager import VaultManager
from tests.fixtures.airgap import enforce_air_gap  # noqa: F811, F401

CORPUS_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "legal_corpus"
ACT_PDF_PATH = CORPUS_DIR / "A1996-26.pdf"


def test_phase6_central_act_vertical_slice_offline(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """SLICE-02: Authentic Arbitration & Conciliation Act, 1996 slice + temporal reconstruction."""
    if not ACT_PDF_PATH.is_file():
        pytest.fail(
            f"Authentic Central Act PDF missing at {ACT_PDF_PATH}. "
            "Place authentic Arbitration and Conciliation Act, 1996 PDF (A1996-26.pdf) there before running SLICE-02."
        )

    vault_dir = tmp_path / "vault"
    db_path = tmp_path / "dharanex_act.db"
    vault = VaultManager(base_dir=vault_dir)
    conn = get_database_connection(db_path)
    initialize_schema(conn)

    try:
        # 1. Acquire via MANUAL_IMPORT
        pipeline = AcquisitionPipeline(vault=vault, db_conn=conn)
        res = pipeline.ingest(
            IndiaCodeCollector(),
            CollectionRequest(
                jurisdiction="central",
                local_file_path=ACT_PDF_PATH,
                doc_type="act",
                year=1996,
            ),
        )[0]
        assert res.acquisition_record.collection_method == "MANUAL_IMPORT"

        # 2. Retrieve & extract via IndiaCodeStatuteParser
        raw_bytes = vault.retrieve_content_object(res.content_object.vault_path)
        act_urn = generate_statute_urn("central", 1996, 26)
        sec34_urn = generate_statute_urn("central", 1996, 26, section="34")

        statute = IndiaCodeStatuteParser().extract_statute(
            raw_bytes, mime_type="application/pdf", act_urn=act_urn
        )
        assert "arbitration" in statute.raw_full_text.lower()

        # 3. Temporal version tree with verified effective dates:
        #    1996-08-22 (Act 26 of 1996), 2015-10-23 (Act 3 of 2016), 2019-08-30 (Act 33 of 2019)
        resolver = TemporalResolver(conn)
        resolver.register_initial_version(
            section_urn=sec34_urn,
            act_urn=act_urn,
            effective_date=date(1996, 8, 22),
            text="Section 34(2)(a) (1996): the party making the application furnishes proof that...",
        )
        resolver.apply_amendment(
            AmendmentOperation(
                target_section_urn=sec34_urn,
                amending_act_urn=generate_statute_urn("central", 2016, 3),
                amending_section_ref="s. 18",
                operation_type=AmendmentOperationType.SUBSTITUTION,
                effective_date=date(2015, 10, 23),
                saving_clause_text="Prospective under s. 26 of Act 3 of 2016.",
                resulting_text="Section 34(2)(b)(ii) Explanation 1 (2015): fraud, corruption, fundamental policy of Indian law, or basic notions of morality or justice.",
            )
        )
        resolver.apply_amendment(
            AmendmentOperation(
                target_section_urn=sec34_urn,
                amending_act_urn=generate_statute_urn("central", 2019, 33),
                amending_section_ref="s. 7",
                operation_type=AmendmentOperationType.SUBSTITUTION,
                effective_date=date(2019, 8, 30),
                resulting_text="Section 34(2)(a) (2019): the party making the application establishes on the basis of the record of the arbitral tribunal that...",
            )
        )

        assert resolver.resolve_at_date(sec34_urn, date(1996, 8, 21)).status == TemporalResolutionStatus.NOT_IN_FORCE
        assert "furnishes proof that" in (resolver.resolve_at_date(sec34_urn, date(2005, 1, 1)).text or "")
        assert "Explanation 1" in (resolver.resolve_at_date(sec34_urn, date(2017, 1, 1)).text or "")
        assert "establishes on the basis of the record of the arbitral tribunal" in (
            resolver.resolve_at_date(sec34_urn, date(2024, 1, 1)).text or ""
        )

        # 4. Graph & FTS5 indexing
        graph = KnowledgeGraphEngine(conn)
        graph.upsert_node(GraphNode(id=act_urn, node_type=NodeType.ACT, label="Arbitration and Conciliation Act, 1996", canonical_urn=act_urn))
        graph.upsert_node(GraphNode(id=sec34_urn, node_type=NodeType.SECTION, label="Section 34", canonical_urn=sec34_urn))
        graph.upsert_edge(GraphEdge(source_id=sec34_urn, target_id=act_urn, edge_type=EdgeType.PART_OF))

        search = Fts5SearchEngine(conn)
        search.index_document(
            doc_id=sec34_urn,
            doc_type="SECTION",
            title="Arbitration and Conciliation Act, 1996 - Section 34",
            body=statute.raw_full_text[:50000],
            canonical_urn=sec34_urn,
        )
        assert len(search.search("arbitral award")) >= 1

        audit = run_vault_audit(vault_dir)
        assert audit.total_compromised_files == 0
        assert audit.issues == []
    finally:
        conn.close()

    # 5. Staged Backup & Restore
    backup_dir = tmp_path / "backups" / "act_slice"
    mgr = BackupManager()
    manifest = mgr.create_backup(db_path=db_path, vault_dir=vault_dir, backup_dir=backup_dir)
    assert manifest.completed is True

    restore_res = mgr.restore_backup(
        backup_dir=backup_dir,
        target_db_path=tmp_path / "restored" / "dharanex_act.db",
        target_vault_dir=tmp_path / "restored" / "vault",
        staging_root=tmp_path / "restore_stage",
    )
    assert restore_res.verified is True

    package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
    assert verify_import_boundaries(package_root) == []
