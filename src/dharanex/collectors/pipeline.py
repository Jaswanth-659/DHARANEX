"""DHARANEX Acquisition Pipeline Bridge.

Connects BaseCollector outputs directly into Phase 1's VaultManager,
DocumentSidecar exporter, ContentObjectRepository, AcquisitionRepository,
and CoverageGapRepository.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import List

from dharanex.collectors.base import BaseCollector, CollectedArtifact, CollectionRequest
from dharanex.collectors.http_client import SourceAccessRestrictedError
from dharanex.core.provenance import AcquisitionRecord, ContentObjectRecord
from dharanex.registry.models import CoverageGapRecord
from dharanex.storage.repositories import (
    AcquisitionRepository,
    ContentObjectRepository,
    CoverageGapRepository,
)
from dharanex.vault.manager import ContentObject, VaultManager
from dharanex.vault.sidecar import DocumentSidecar, export_sidecar


@dataclass(frozen=True)
class IngestionResult:
    """Result of ingesting a single CollectedArtifact into vault and SQLite."""

    content_object: ContentObject
    acquisition_record: AcquisitionRecord
    sidecar_path: Path


class AcquisitionPipeline:
    """Coordinates collection -> vault storage -> sidecar export -> SQLite persistence."""

    def __init__(self, vault: VaultManager, db_conn: sqlite3.Connection) -> None:
        self.vault = vault
        self.db_conn = db_conn
        self.content_repo = ContentObjectRepository(db_conn)
        self.acq_repo = AcquisitionRepository(db_conn)
        self.gap_repo = CoverageGapRepository(db_conn)

    def persist_artifact(
        self, collector: BaseCollector, artifact: CollectedArtifact
    ) -> IngestionResult:
        """Persist a single CollectedArtifact into the vault, sidecar, and SQLite."""
        now_iso = datetime.now(timezone.utc).isoformat()

        content_obj = self.vault.store_content_object(
            content=artifact.raw_bytes,
            jurisdiction=artifact.jurisdiction,
            doc_type=artifact.doc_type,
            year=artifact.year,
            ext=artifact.ext,
            mime_type=artifact.mime_type,
        )

        rel_path = str(content_obj.vault_path.relative_to(self.vault.base_dir))
        self.content_repo.upsert(
            ContentObjectRecord(
                sha256=content_obj.sha256,
                file_size_bytes=content_obj.file_size_bytes,
                mime_type=content_obj.mime_type,
                vault_relative_path=rel_path,
                integrity_verified_at=now_iso,
                created_at=now_iso,
            )
        )

        acq_record = AcquisitionRecord(
            sha256=content_obj.sha256,
            source_url=artifact.source_url,
            acquisition_timestamp=artifact.acquisition_timestamp,
            collector_name=collector.collector_name,
            collector_version=collector.collector_version,
            collection_method=artifact.collection_method,
            source_tier=artifact.source_tier,
            http_status=artifact.http_status,
            http_etag=artifact.http_etag,
            http_last_modified=artifact.http_last_modified,
            license_type=artifact.license_type,
            license_terms_url=artifact.license_terms_url,
            signature_status=artifact.signature_status,
            signature_evidence=artifact.signature_evidence,
        )
        self.acq_repo.insert(acq_record)

        sidecar = DocumentSidecar(
            sha256=content_obj.sha256,
            file_size_bytes=content_obj.file_size_bytes,
            mime_type=content_obj.mime_type,
            acquisition_timestamp=acq_record.acquisition_timestamp,
            source_url=acq_record.source_url,
            collector_version=acq_record.collector_version,
            collection_method=acq_record.collection_method,
            license_type=acq_record.license_type,
            license_terms_url=acq_record.license_terms_url,
            signature_status=acq_record.signature_status.value,
            signature_evidence=acq_record.signature_evidence,
        )
        sidecar_path = content_obj.vault_path.parent / f"{content_obj.vault_path.name}.meta.json"
        export_sidecar(sidecar_path, sidecar)

        return IngestionResult(
            content_object=content_obj,
            acquisition_record=acq_record,
            sidecar_path=sidecar_path,
        )

    def ingest(
        self, collector: BaseCollector, request: CollectionRequest
    ) -> List[IngestionResult]:
        """Run a collector for the request and persist all artifacts.

        If SourceAccessRestrictedError occurs, records a COVERAGE_GAP in SQLite
        and re-raises or returns empty list? Records the gap and returns empty list
        so batch pipelines continue cleanly while preserving gap visibility.
        """
        try:
            artifacts = collector.collect(request)
        except SourceAccessRestrictedError as exc:
            self.gap_repo.insert(
                CoverageGapRecord(
                    source_id=collector.source_id,
                    jurisdiction_code=request.jurisdiction,
                    reason=exc.reason,
                    details=str(exc),
                )
            )
            return []

        return [self.persist_artifact(collector, art) for art in artifacts]
