"""Unit tests for extensible BaseCollector, BaseParser, and AcquisitionPipeline."""

from pathlib import Path
import sqlite3
import pytest

from dharanex.collectors.base import BaseCollector, CollectedArtifact, CollectionRequest
from dharanex.collectors.pipeline import AcquisitionPipeline
from dharanex.core.airgap import verify_import_boundaries
from dharanex.core.provenance import SourceTier
from dharanex.parsers.base import BaseParser, ParsedDocumentStub
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.repositories import (
    AcquisitionRepository,
    ContentObjectRepository,
)
from dharanex.vault.manager import VaultManager
from dharanex.vault.sidecar import load_sidecar
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


class DummyTribunalCollector(BaseCollector):
    """Example custom tribunal collector onboarded without modifying core pipeline."""

    source_id = "in-union-tribunal-ngt"
    collector_name = "ngt_dummy_collector"
    collector_version = "0.1.0"

    def collect(self, request: CollectionRequest) -> list[CollectedArtifact]:
        return [
            CollectedArtifact(
                raw_bytes=b"%PDF-1.4\nDummy NGT Order Content\n",
                jurisdiction="ngt",
                doc_type="order",
                year=2024,
                ext="pdf",
                mime_type="application/pdf",
                source_url=request.target_url or "https://greentribunal.gov.in/order/1.pdf",
                collection_method="MANUAL_IMPORT",
                source_tier=SourceTier.OFFICIAL_PRIMARY,
                license_type="OGDL_INDIA",
            )
        ]


class DummyPdfParser(BaseParser):
    """Example offline parser onboarded without modifying core pipeline."""

    def can_parse(self, mime_type: str, doc_type: str) -> bool:
        return mime_type == "application/pdf"

    def parse(self, content: bytes, metadata: dict) -> ParsedDocumentStub:
        return ParsedDocumentStub(
            raw_text_preview=content.decode("utf-8", errors="replace")[:100],
            char_count=len(content),
            metadata=metadata,
        )


def test_custom_collector_and_parser_registration(enforce_air_gap):  # noqa: F811
    """Demonstrates onboarding a dummy tribunal collector + parser completely offline."""
    collector = DummyTribunalCollector()
    parser = DummyPdfParser()

    artifacts = collector.collect(CollectionRequest(jurisdiction="ngt"))
    assert len(artifacts) == 1
    art = artifacts[0]
    assert parser.can_parse(art.mime_type, art.doc_type)
    parsed = parser.parse(art.raw_bytes, {"source_url": art.source_url})
    assert "Dummy NGT Order Content" in parsed.raw_text_preview


def test_acquisition_pipeline_persists_to_vault_and_sqlite(
    tmp_path: Path, enforce_air_gap  # noqa: F811
):
    """Runs AcquisitionPipeline.ingest offline and verifies vault, sidecar, and SQLite rows."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    conn = get_database_connection(tmp_path / "pipeline.db")
    initialize_schema(conn)

    try:
        pipeline = AcquisitionPipeline(vault=vault, db_conn=conn)
        collector = DummyTribunalCollector()
        results = pipeline.ingest(collector, CollectionRequest(jurisdiction="ngt"))

        assert len(results) == 1
        res = results[0]
        assert res.content_object.vault_path.exists()
        assert res.sidecar_path.exists()

        sidecar = load_sidecar(res.sidecar_path)
        assert sidecar.sha256 == res.content_object.sha256
        assert sidecar.license_type == "OGDL_INDIA"

        content_repo = ContentObjectRepository(conn)
        acq_repo = AcquisitionRepository(conn)
        assert content_repo.get_by_sha256(res.content_object.sha256) is not None
        acqs = acq_repo.get_by_sha256(res.content_object.sha256)
        assert len(acqs) == 1
        assert acqs[0].collector_name == "ngt_dummy_collector"
    finally:
        conn.close()


def test_parsers_pass_airgap_import_linter():
    """Confirms dharanex.parsers and all non-collector packages have zero network imports."""
    package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
    violations = verify_import_boundaries(package_root)
    assert violations == []
