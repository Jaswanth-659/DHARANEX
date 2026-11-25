"""End-to-end integration test for Phase 1 Vertical Slice.

Verifies the complete offline pipeline:
acquire bytes -> SHA-256 -> vault storage -> acquisition provenance ->
reproducible sidecar -> internal URN/UUIDv5 -> scoped citation aliases ->
SQLite WAL persistence -> judicial treatment -> stream-based vault audit,
all running under strict air-gap enforcement (zero outbound network/DNS).
"""

from datetime import datetime, timezone
from pathlib import Path
import pytest

from dharanex.core.citation import (
    CaseCompositeKey,
    CitationAlias,
    normalize_citation,
)
from dharanex.core.identity import (
    derive_entity_uuid,
    generate_internal_decision_urn,
)
from dharanex.core.provenance import (
    AcquisitionRecord,
    AuthorityStatus,
    ContentObjectRecord,
    JudicialTreatmentRecord,
    JudicialTreatmentType,
    SignatureStatus,
    SourceTier,
)
from dharanex.storage.db import get_database_connection, initialize_schema
from dharanex.storage.repositories import (
    AcquisitionRepository,
    CitationAliasRepository,
    ContentObjectRepository,
    DecisionRepository,
    JudicialTreatmentRepository,
)
from dharanex.vault.audit import run_vault_audit
from dharanex.vault.manager import VaultManager
from dharanex.vault.sidecar import DocumentSidecar, export_sidecar
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_end_to_end_phase1_pipeline_offline(tmp_path: Path, enforce_air_gap):  # noqa: F811
    """Complete Phase 1 pipeline running 100% offline under enforce_air_gap."""
    vault_dir = tmp_path / "vault"
    db_path = tmp_path / "dharanex.db"

    # 1. Initialize Vault and SQLite WAL database
    vault = VaultManager(base_dir=vault_dir)
    conn = get_database_connection(db_path)
    initialize_schema(conn)

    content_repo = ContentObjectRepository(conn)
    acq_repo = AcquisitionRepository(conn)
    decision_repo = DecisionRepository(conn)
    alias_repo = CitationAliasRepository(conn)
    treatment_repo = JudicialTreatmentRepository(conn)

    try:
        # 2. Simulate acquired Supreme Court judgment byte stream
        judgment_bytes = b"%PDF-1.4\n% Sample Supreme Court Judgment 2024 INSC 123\n"
        now_iso = datetime.now(timezone.utc).isoformat()

        # 3 & 4. Store in content-addressed vault (computes SHA-256)
        content_obj = vault.store_content_object(
            content=judgment_bytes,
            jurisdiction="sci",
            doc_type="judgment",
            year=2024,
            ext="pdf",
            mime_type="application/pdf",
        )

        # Store identical bytes a second time -> deduplicated on disk
        content_obj_dup = vault.store_content_object(
            content=judgment_bytes,
            jurisdiction="sci",
            doc_type="judgment",
            year=2024,
            ext="pdf",
            mime_type="application/pdf",
        )
        assert content_obj.sha256 == content_obj_dup.sha256
        assert content_obj.vault_path == content_obj_dup.vault_path

        # 5. Persist ContentObject + two independent AcquisitionRecords
        rel_path = str(content_obj.vault_path.relative_to(vault_dir))
        content_repo.upsert(
            ContentObjectRecord(
                sha256=content_obj.sha256,
                file_size_bytes=content_obj.file_size_bytes,
                mime_type=content_obj.mime_type,
                vault_relative_path=rel_path,
                integrity_verified_at=now_iso,
                created_at=now_iso,
            )
        )

        acq1 = AcquisitionRecord(
            id="acq-sci-1",
            sha256=content_obj.sha256,
            source_url="https://sci.gov.in/escr/2024/123.pdf",
            acquisition_timestamp=now_iso,
            collector_name="sci_escr_collector",
            collector_version="0.1.0",
            collection_method="DIRECT_DOWNLOAD",
            source_tier=SourceTier.OFFICIAL_PRIMARY,
            license_type="OGDL_INDIA",
            license_terms_url="https://data.gov.in/ogdl",
            signature_status=SignatureStatus.UNVERIFIED,
        )
        acq2 = AcquisitionRecord(
            id="acq-archive-2",
            sha256=content_obj.sha256,
            source_url="https://indiacode.nic.in/mirror/2024_123.pdf",
            acquisition_timestamp=now_iso,
            collector_name="archive_collector",
            collector_version="0.1.0",
            collection_method="API_STREAM",
            source_tier=SourceTier.VERIFIED_PUBLIC_ARCHIVE,
            license_type="OGDL_INDIA",
            signature_status=SignatureStatus.UNVERIFIED,
        )
        acq_repo.insert(acq1)
        acq_repo.insert(acq2)

        # Verify 1 content object, 2 acquisition records
        assert len(acq_repo.get_by_sha256(content_obj.sha256)) == 2

        # 6. Write reproducible .meta.json sidecar
        sidecar = DocumentSidecar(
            sha256=content_obj.sha256,
            file_size_bytes=content_obj.file_size_bytes,
            mime_type=content_obj.mime_type,
            acquisition_timestamp=acq1.acquisition_timestamp,
            source_url=acq1.source_url,
            collector_version=acq1.collector_version,
            collection_method=acq1.collection_method,
            license_type=acq1.license_type,
            license_terms_url=acq1.license_terms_url,
            signature_status=acq1.signature_status.value,
        )
        sidecar_path = content_obj.vault_path.with_suffix(".pdf.meta.json")
        export_sidecar(sidecar_path, sidecar)
        assert sidecar_path.exists()

        # 7. Generate internal legal decision URN and derived deterministic UUIDv5
        composite = CaseCompositeKey(
            court="Supreme Court of India",
            case_type="Civil Appeal",
            case_number="1234",
            year=2020,
        )
        case_slug = composite.slug.split(":", 1)[1]  # "ca_1234_2020"
        canonical_urn = generate_internal_decision_urn(
            jurisdiction="sci",
            case_slug=case_slug,
            decision_date="2024-01-15",
            decision_type="judgment",
            ordinal=1,
        )
        decision_uuid = derive_entity_uuid(canonical_urn)

        decision_repo.insert(
            id=decision_uuid,
            canonical_urn=canonical_urn,
            court="sci",
            doc_type="judgment",
            year=2024,
            case_slug=case_slug,
            decision_date="2024-01-15",
            decision_type="judgment",
            ordinal=1,
            sha256=content_obj.sha256,
            authority_status=AuthorityStatus.UNASSESSED.value,
        )

        # 8. Map external citations into scoped alias table
        norm_neutral = normalize_citation("2024 INSC 123")
        norm_scc = normalize_citation("(2024) 4 SCC 100")

        alias_repo.insert(
            CitationAlias(
                decision_id=decision_uuid,
                jurisdiction="sci",
                citation_type=norm_neutral.citation_type,
                citation_raw=norm_neutral.citation_raw,
                citation_normalized=norm_neutral.citation_normalized,
                is_primary_external_id=True,
                source_attribution="sci_escr",
            )
        )
        alias_repo.insert(
            CitationAlias(
                decision_id=decision_uuid,
                jurisdiction="sci",
                citation_type=norm_scc.citation_type,
                citation_raw=norm_scc.citation_raw,
                citation_normalized=norm_scc.citation_normalized,
                is_primary_external_id=False,
                source_attribution="scc_reporter",
            )
        )

        # 9. Add a prior decision & judicial treatment relationship
        prior_urn = generate_internal_decision_urn(
            jurisdiction="sci",
            case_slug="wp_135_1970",
            decision_date="1973-04-24",
            decision_type="judgment",
            ordinal=1,
        )
        prior_uuid = derive_entity_uuid(prior_urn)
        decision_repo.insert(
            id=prior_uuid,
            canonical_urn=prior_urn,
            court="sci",
            doc_type="judgment",
            year=1973,
            case_slug="wp_135_1970",
            decision_date="1973-04-24",
            decision_type="judgment",
            ordinal=1,
            sha256=None,
            authority_status=AuthorityStatus.UNASSESSED.value,
        )

        treatment_repo.insert(
            JudicialTreatmentRecord(
                source_decision_id=decision_uuid,
                target_decision_id=prior_uuid,
                treatment_type=JudicialTreatmentType.AFFIRMED,
                source_paragraphs="para 12-18",
                treatment_date="2024-01-15",
                extraction_method="MANUAL_EDITORIAL",
                verification_status="EDITORIALLY_CONFIRMED",
            )
        )

        # 10. Run stream-based vault audit with canonical DB cross-check
        canonical_map = {
            content_obj.sha256: {
                "source_url": acq1.source_url,
                "license_type": acq1.license_type,
            }
        }
        audit_report = run_vault_audit(vault_dir, canonical_records_map=canonical_map)
        assert audit_report.total_files_scanned == 1
        assert audit_report.total_valid_files == 1
        assert audit_report.total_compromised_files == 0
        assert len(audit_report.issues) == 0

        # 11. Query by canonical URN & alternate citation
        row_by_urn = decision_repo.get_by_urn(canonical_urn)
        assert row_by_urn is not None
        assert row_by_urn["id"] == decision_uuid
        assert row_by_urn["authority_status"] == "UNASSESSED"

        aliases_by_scc = alias_repo.get_by_citation("sci", "(2024) 4 SCC 100")
        assert len(aliases_by_scc) == 1
        assert aliases_by_scc[0].decision_id == decision_uuid

        treatments = treatment_repo.get_treatments_for_target(prior_uuid)
        assert len(treatments) == 1
        assert treatments[0].source_decision_id == decision_uuid
        assert treatments[0].treatment_type == JudicialTreatmentType.AFFIRMED

    finally:
        conn.close()
