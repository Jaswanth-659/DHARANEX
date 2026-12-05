"""End-to-end integration test for Phase 3: Canonical Document Modeling & Extraction Engine.

Verifies 100% offline under enforce_air_gap:
1. Vault ingestion of a digital PDF judgment + India Code HTML statute
2. Retrieval of raw bytes from VaultManager with SHA-256 verification
3. Offline extraction via PdfJudgmentExtractor and IndiaCodeStatuteParser
4. Three-layer CanonicalJudgmentRecord & CanonicalStatuteRecord construction
5. AST import boundary verification (zero network imports in schemas/ or parsers/)
"""

from pathlib import Path
import pytest

from dharanex.collectors.base import CollectionRequest
from dharanex.collectors.indiacode import IndiaCodeCollector
from dharanex.collectors.pipeline import AcquisitionPipeline
from dharanex.collectors.sci_scr import SciScrCollector
from dharanex.core.airgap import verify_import_boundaries
from dharanex.core.identity import generate_internal_decision_urn, generate_statute_urn
from dharanex.parsers.indiacode_statute import IndiaCodeStatuteParser
from dharanex.parsers.ocr import TesseractOcrEngine
from dharanex.parsers.pdf_judgment import PdfJudgmentExtractor
from dharanex.schemas.documents import (
    CanonicalJudgmentRecord,
    CanonicalStatuteRecord,
    ExtractionMethod,
    RawSourceRef,
)
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.vault.manager import VaultManager
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401
from tests.unit.test_pdf_judgment_parser import _build_minimal_pdf


def test_phase3_offline_extraction_pipeline(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """End-to-end offline extraction from vault artifacts to canonical three-layer records."""
    vault = VaultManager(base_dir=tmp_path / "vault")
    conn = get_database_connection(tmp_path / "dharanex_p3.db")
    initialize_schema(conn)

    local_dir = tmp_path / "inputs"
    local_dir.mkdir(parents=True, exist_ok=True)

    judgment_pdf = local_dir / "judgment.pdf"
    judgment_pdf.write_bytes(
        _build_minimal_pdf([
            "IN THE SUPREME COURT OF INDIA",
            "2024 INSC 123",
            "Civil Appeal No. 1234 of 2020",
            "CORAM: Justice A.K. Sharma",
            "Date of Judgment: 15-01-2024",
            "1. Leave granted under Article 136.",
            "2. Section 34 of the Arbitration and Conciliation Act, 1996 applies.",
        ])
    )

    statute_html = local_dir / "act.html"
    statute_html.write_bytes(
        b"<html><body><h1>Arbitration and Conciliation Act, 1996</h1>"
        b"<p>Act No. 26 of 1996</p>"
        b"<p>Section 34. Application for setting aside arbitral award.</p>"
        b"<p>(1) Recourse to a Court against an arbitral award may be made.</p>"
        b"</body></html>"
    )

    try:
        pipeline = AcquisitionPipeline(vault=vault, db_conn=conn)
        j_res = pipeline.ingest(
            SciScrCollector(),
            CollectionRequest(
                jurisdiction="sci",
                local_file_path=judgment_pdf,
                doc_type="judgment",
                year=2024,
            ),
        )[0]
        s_res = pipeline.ingest(
            IndiaCodeCollector(),
            CollectionRequest(
                jurisdiction="central",
                local_file_path=statute_html,
                doc_type="act",
                year=1996,
            ),
        )[0]

        # Retrieve verified bytes from vault and extract offline
        j_bytes = vault.retrieve_content_object(j_res.content_object.vault_path)
        s_bytes = vault.retrieve_content_object(s_res.content_object.vault_path)

        j_urn = generate_internal_decision_urn("sci", "ca_1234_2020", "2024-01-15", "judgment", 1)
        s_urn = generate_statute_urn("central", 1996, 26)

        pdf_extractor = PdfJudgmentExtractor(ocr_engine=TesseractOcrEngine())
        statute_parser = IndiaCodeStatuteParser()

        extracted_j = pdf_extractor.extract_judgment(j_bytes, container_urn=j_urn)
        extracted_s = statute_parser.extract_statute(s_bytes, mime_type="text/html", act_urn=s_urn)

        canonical_j = CanonicalJudgmentRecord(
            raw=RawSourceRef(
                sha256=j_res.content_object.sha256,
                acquisition_id=j_res.acquisition_record.id,
                canonical_urn=j_urn,
                source_tier=j_res.acquisition_record.source_tier,
                mime_type="application/pdf",
            ),
            extracted=extracted_j,
        )
        canonical_s = CanonicalStatuteRecord(
            raw=RawSourceRef(
                sha256=s_res.content_object.sha256,
                acquisition_id=s_res.acquisition_record.id,
                canonical_urn=s_urn,
                source_tier=s_res.acquisition_record.source_tier,
                mime_type="text/html",
            ),
            extracted=extracted_s,
        )

        assert canonical_j.extracted.extraction_method == ExtractionMethod.DIGITAL_PDF
        assert len(canonical_j.extracted.paragraphs) == 2
        assert canonical_j.extracted.paragraphs[0].full_urn == f"{j_urn}#p1"

        assert canonical_s.extracted.extraction_method == ExtractionMethod.HTML_DSPACE
        assert len(canonical_s.extracted.sections) == 1
        assert canonical_s.extracted.sections[0].full_urn == f"{s_urn}:s34"

        package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
        assert verify_import_boundaries(package_root) == []
    finally:
        conn.close()
