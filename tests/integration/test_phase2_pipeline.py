"""End-to-end integration test for Phase 2: National Source Registry & Adapter Framework.

Verifies completely offline under enforce_air_gap:
1. Seeding the full National Legal Source Registry (Union, 28 States, 8 UTs, 25 HCs, Tribunals, India Code)
2. Ingesting via SciScrCollector and IndiaCodeCollector into VaultManager + .meta.json + SQLite
3. Running stream-based vault integrity audit with zero discrepancies
4. Running AST import boundary verification across all non-collector modules
"""

from pathlib import Path
import pytest

from dharanex.collectors.base import CollectionRequest
from dharanex.collectors.indiacode import IndiaCodeCollector
from dharanex.collectors.pipeline import AcquisitionPipeline
from dharanex.collectors.sci_scr import SciScrCollector
from dharanex.core.airgap import verify_import_boundaries
from dharanex.registry.loader import load_seed_registry
from dharanex.registry.models import JurisdictionLevel
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.repositories import (
    AcquisitionRepository,
    ContentObjectRepository,
    LegalSourceRepository,
)
from dharanex.vault.audit import run_vault_audit
from dharanex.vault.manager import VaultManager
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_phase2_registry_and_adapter_pipeline_offline(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """Full Phase 2 offline integration run from registry seeding through vault audit."""
    vault_dir = tmp_path / "vault"
    db_path = tmp_path / "dharanex_p2.db"
    fixtures_dir = tmp_path / "local_fixtures"
    fixtures_dir.mkdir(parents=True, exist_ok=True)

    sci_pdf = fixtures_dir / "2024_INSC_123.pdf"
    sci_pdf.write_bytes(b"%PDF-1.4\nSupreme Court of India 2024 INSC 123\n")

    act_pdf = fixtures_dir / "A1996-26.pdf"
    act_pdf.write_bytes(b"%PDF-1.4\nArbitration and Conciliation Act 1996\n")

    vault = VaultManager(base_dir=vault_dir)
    conn = get_database_connection(db_path)
    initialize_schema(conn)

    try:
        # 1. Seed National Legal Source Registry
        seeded_count = load_seed_registry(conn)
        assert seeded_count >= 50

        all_sources = LegalSourceRepository(conn).get_all()
        states = {s.jurisdiction_code for s in all_sources if s.jurisdiction_level == JurisdictionLevel.STATE}
        uts = {s.jurisdiction_code for s in all_sources if s.jurisdiction_level == JurisdictionLevel.UT}
        assert len(states) == 28
        assert len(uts) == 8

        # 2. Ingest SCI judgment & India Code Act via offline local-import mode
        pipeline = AcquisitionPipeline(vault=vault, db_conn=conn)
        sci_results = pipeline.ingest(
            SciScrCollector(),
            CollectionRequest(
                jurisdiction="sci",
                local_file_path=sci_pdf,
                doc_type="judgment",
                year=2024,
            ),
        )
        act_results = pipeline.ingest(
            IndiaCodeCollector(),
            CollectionRequest(
                jurisdiction="central",
                local_file_path=act_pdf,
                doc_type="act",
                year=1996,
            ),
        )
        assert len(sci_results) == 1
        assert len(act_results) == 1

        # 3. Verify SQLite persistence
        content_repo = ContentObjectRepository(conn)
        acq_repo = AcquisitionRepository(conn)
        assert content_repo.get_by_sha256(sci_results[0].content_object.sha256) is not None
        assert content_repo.get_by_sha256(act_results[0].content_object.sha256) is not None
        assert len(acq_repo.get_by_sha256(sci_results[0].content_object.sha256)) == 1
        assert len(acq_repo.get_by_sha256(act_results[0].content_object.sha256)) == 1

        # 4. Run stream-based vault audit
        audit_report = run_vault_audit(vault_dir)
        assert audit_report.total_files_scanned == 2
        assert audit_report.total_valid_files == 2
        assert audit_report.total_compromised_files == 0
        assert audit_report.issues == []

        # 5. Verify AST air-gap import boundary across entire package
        package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
        assert verify_import_boundaries(package_root) == []
    finally:
        conn.close()
