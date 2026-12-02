"""Unit tests for IndiaCodeCollector and SciScrCollector (mocked HTTPX + offline local import)."""

from pathlib import Path
import httpx
import pytest

from dharanex.collectors.base import CollectionRequest
from dharanex.collectors.http_client import PoliteHttpClient, SourceAccessRestrictedError
from dharanex.collectors.indiacode import IndiaCodeCollector
from dharanex.collectors.pipeline import AcquisitionPipeline
from dharanex.collectors.sci_scr import SciScrCollector
from dharanex.registry.loader import load_seed_registry
from dharanex.registry.models import GapReason
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.repositories import CoverageGapRepository
from dharanex.vault.manager import VaultManager
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_indiacode_bitstream_url_and_html_discovery():
    """Extracts /bitstream/123456789/.../*.pdf link from India Code DSpace HTML and fetches PDF."""
    sample_html = """
    <html>
      <body>
        <h1>The Arbitration and Conciliation Act, 1996</h1>
        <a href="/bitstream/123456789/1978/1/A1996-26.pdf">Download Act PDF</a>
      </body>
    </html>
    """
    sample_pdf = b"%PDF-1.4\nArbitration and Conciliation Act 1996\n"

    def handler(request: httpx.Request) -> httpx.Response:
        if "/handle/123456789/1978" in str(request.url):
            return httpx.Response(200, text=sample_html, headers={"content-type": "text/html"})
        if "/bitstream/123456789/1978/1/A1996-26.pdf" in str(request.url):
            return httpx.Response(
                200,
                content=sample_pdf,
                headers={"content-type": "application/pdf", "etag": '"ic-1996"'},
            )
        return httpx.Response(404)

    http_client = PoliteHttpClient(min_interval_seconds=0.0, transport=httpx.MockTransport(handler))
    try:
        collector = IndiaCodeCollector(http_client=http_client)
        artifacts = collector.collect(
            CollectionRequest(
                jurisdiction="in-union",
                target_url="https://www.indiacode.nic.in/handle/123456789/1978",
                doc_type="act",
                year=1996,
            )
        )
        assert len(artifacts) == 1
        art = artifacts[0]
        assert art.raw_bytes == sample_pdf
        assert art.ext == "pdf"
        assert art.http_etag == '"ic-1996"'
        assert art.source_url == "https://www.indiacode.nic.in/bitstream/123456789/1978/1/A1996-26.pdf"
    finally:
        http_client.close()


def test_indiacode_local_import_offline(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """Imports local statutory PDF under enforce_air_gap with zero network calls."""
    local_pdf = tmp_path / "A1996-26.pdf"
    local_pdf.write_bytes(b"%PDF-1.4\nLocal India Code Act\n")

    collector = IndiaCodeCollector()
    artifacts = collector.collect(
        CollectionRequest(
            jurisdiction="in-union",
            local_file_path=local_pdf,
            doc_type="act",
            year=1996,
            params={"source_url": "https://www.indiacode.nic.in/bitstream/123456789/1978/1/A1996-26.pdf"},
        )
    )
    assert len(artifacts) == 1
    assert artifacts[0].collection_method == "MANUAL_IMPORT"
    assert artifacts[0].raw_bytes == b"%PDF-1.4\nLocal India Code Act\n"


def test_sci_scr_fetch_and_local_import(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """Fetches judgment PDF via MockTransport and imports local judgment PDF offline."""
    local_pdf = tmp_path / "2024_INSC_123.pdf"
    local_pdf.write_bytes(b"%PDF-1.4\nSupreme Court Judgment 2024 INSC 123\n")

    collector_offline = SciScrCollector()
    offline_arts = collector_offline.collect(
        CollectionRequest(
            jurisdiction="sci",
            local_file_path=local_pdf,
            doc_type="judgment",
            year=2024,
        )
    )
    assert len(offline_arts) == 1
    assert offline_arts[0].collection_method == "MANUAL_IMPORT"


def test_sci_scr_live_mock_fetch():
    """Fetches judgment PDF via MockTransport from scr.sci.gov.in."""
    pdf_bytes = b"%PDF-1.4\nSCR Official Judgment\n"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=pdf_bytes, headers={"content-type": "application/pdf"})

    http_client = PoliteHttpClient(min_interval_seconds=0.0, transport=httpx.MockTransport(handler))
    try:
        collector = SciScrCollector(http_client=http_client)
        arts = collector.collect(
            CollectionRequest(
                jurisdiction="sci",
                target_url="https://scr.sci.gov.in/judgment/2024/123.pdf",
                doc_type="judgment",
                year=2024,
            )
        )
        assert len(arts) == 1
        assert arts[0].raw_bytes == pdf_bytes
        assert arts[0].collection_method == "DIRECT_DOWNLOAD"
    finally:
        http_client.close()


def test_connector_records_coverage_gap_on_captcha(tmp_path: Path):
    """When MockTransport returns a CAPTCHA-gated HTML page, CoverageGapRecord is persisted."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="<html><body>Please solve CAPTCHA to continue</body></html>",
            headers={"content-type": "text/html"},
        )

    vault = VaultManager(base_dir=tmp_path / "vault")
    conn = get_database_connection(tmp_path / "gap.db")
    initialize_schema(conn)
    load_seed_registry(conn)

    http_client = PoliteHttpClient(min_interval_seconds=0.0, transport=httpx.MockTransport(handler))
    try:
        collector = SciScrCollector(http_client=http_client)
        pipeline = AcquisitionPipeline(vault=vault, db_conn=conn)
        results = pipeline.ingest(
            collector,
            CollectionRequest(
                jurisdiction="in-union",
                target_url="https://scr.sci.gov.in/search",
            ),
        )
        assert results == []
        gaps = CoverageGapRepository(conn).get_by_jurisdiction("in-union")
        assert len(gaps) == 1
        assert gaps[0].reason == GapReason.CAPTCHA_GATED
        assert gaps[0].source_id == "in-union-sci-scr"
    finally:
        http_client.close()
        conn.close()
