"""DHARANEX India Code Central & State Legislation Collector.

Targets verified DSpace repository structures on https://www.indiacode.nic.in/
(/handle/123456789/{id} and /bitstream/123456789/{id}/{seq}/{filename.pdf})
and supports offline local-file import mode per ADAPT-03 and D2-05.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from dharanex.collectors.base import BaseCollector, CollectedArtifact, CollectionRequest
from dharanex.collectors.http_client import PoliteHttpClient
from dharanex.core.provenance import SourceTier


class IndiaCodeCollector(BaseCollector):
    """Primary source connector for India Code (indiacode.nic.in)."""

    source_id = "in-union-indiacode"
    collector_name = "indiacode_dspace_collector"
    collector_version = "0.1.0"
    base_url = "https://www.indiacode.nic.in"

    def __init__(self, http_client: Optional[PoliteHttpClient] = None) -> None:
        self._http_client = http_client

    @staticmethod
    def build_bitstream_url(handle_id: str, sequence: int = 1, filename: str = "act.pdf") -> str:
        """Build a canonical DSpace bitstream URL for India Code."""
        return f"https://www.indiacode.nic.in/bitstream/123456789/{handle_id}/{sequence}/{filename}"

    def _extract_pdf_bitstream_url(self, html: str, page_url: str) -> Optional[str]:
        soup = BeautifulSoup(html, "html.parser")
        for a_tag in soup.find_all("a", href=True):
            href = str(a_tag["href"])
            if "/bitstream/" in href and href.lower().endswith(".pdf"):
                return urljoin(page_url, href)
        return None

    def collect(self, request: CollectionRequest) -> List[CollectedArtifact]:
        """Collect statutory PDF/HTML from local import or controlled India Code fetch."""
        if request.local_file_path is not None:
            local_path = Path(request.local_file_path)
            raw_bytes = local_path.read_bytes()
            ext = local_path.suffix.lstrip(".").lower() or "pdf"
            mime = "application/pdf" if ext == "pdf" else "text/html"
            source_url = str(
                request.params.get("source_url")
                or request.target_url
                or f"{self.base_url}/local-import/{local_path.name}"
            )
            return [
                CollectedArtifact(
                    raw_bytes=raw_bytes,
                    jurisdiction=request.jurisdiction,
                    doc_type=request.doc_type,
                    year=request.year,
                    ext=ext,
                    mime_type=mime,
                    source_url=source_url,
                    collection_method="MANUAL_IMPORT",
                    source_tier=SourceTier.OFFICIAL_PRIMARY,
                    license_type="OGDL_INDIA",
                    license_terms_url="https://data.gov.in/open-government-data-license-india",
                )
            ]

        if not request.target_url:
            raise ValueError("Either local_file_path or target_url must be provided")

        own_client = False
        client = self._http_client
        if client is None:
            client = PoliteHttpClient()
            own_client = True

        try:
            resp = client.get(request.target_url)
            content_type = resp.headers.get("content-type", "").lower()

            # If target_url is a DSpace /handle/ HTML page, discover the PDF bitstream link
            if "text/html" in content_type and "/handle/" in request.target_url:
                pdf_url = self._extract_pdf_bitstream_url(resp.text, request.target_url)
                if pdf_url:
                    pdf_resp = client.get(pdf_url)
                    return [
                        CollectedArtifact(
                            raw_bytes=pdf_resp.content,
                            jurisdiction=request.jurisdiction,
                            doc_type=request.doc_type,
                            year=request.year,
                            ext="pdf",
                            mime_type="application/pdf",
                            source_url=pdf_url,
                            collection_method="DIRECT_DOWNLOAD",
                            source_tier=SourceTier.OFFICIAL_PRIMARY,
                            http_status=pdf_resp.status_code,
                            http_etag=pdf_resp.headers.get("etag"),
                            http_last_modified=pdf_resp.headers.get("last-modified"),
                            license_type="OGDL_INDIA",
                            license_terms_url="https://data.gov.in/open-government-data-license-india",
                        )
                    ]

            ext = "pdf" if "application/pdf" in content_type or request.target_url.lower().endswith(".pdf") else "html"
            mime = "application/pdf" if ext == "pdf" else "text/html"
            return [
                CollectedArtifact(
                    raw_bytes=resp.content,
                    jurisdiction=request.jurisdiction,
                    doc_type=request.doc_type,
                    year=request.year,
                    ext=ext,
                    mime_type=mime,
                    source_url=request.target_url,
                    collection_method="DIRECT_DOWNLOAD",
                    source_tier=SourceTier.OFFICIAL_PRIMARY,
                    http_status=resp.status_code,
                    http_etag=resp.headers.get("etag"),
                    http_last_modified=resp.headers.get("last-modified"),
                    license_type="OGDL_INDIA",
                    license_terms_url="https://data.gov.in/open-government-data-license-india",
                )
            ]
        finally:
            if own_client:
                client.close()
