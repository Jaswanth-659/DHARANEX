"""DHARANEX Supreme Court of India (SCR Portal) Collector.

Targets the consolidated Supreme Court Reports (SCR) Portal (https://scr.sci.gov.in/)
for controlled fetch and supports offline local-file import mode per ADAPT-03 and D2-05.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from dharanex.collectors.base import BaseCollector, CollectedArtifact, CollectionRequest
from dharanex.collectors.http_client import PoliteHttpClient
from dharanex.core.provenance import SourceTier


class SciScrCollector(BaseCollector):
    """Primary source connector for Supreme Court of India SCR Portal (scr.sci.gov.in)."""

    source_id = "in-union-sci-scr"
    collector_name = "sci_scr_collector"
    collector_version = "0.1.0"
    base_url = "https://scr.sci.gov.in"

    def __init__(self, http_client: Optional[PoliteHttpClient] = None) -> None:
        self._http_client = http_client

    def collect(self, request: CollectionRequest) -> List[CollectedArtifact]:
        """Collect Supreme Court judgment artifact from local import or controlled fetch."""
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
