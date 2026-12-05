"""DHARANEX SQLite Repositories.

Provides typed persistence repositories for ContentObject, AcquisitionRecord,
Decision, CitationAlias, JudicialTreatment, and Quarantine records.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Dict, List, Optional
from dharanex.core.citation import CitationAlias, CitationType, QuarantineReason, QuarantineRecord
from dharanex.core.provenance import (
    AcquisitionRecord,
    ContentObjectRecord,
    JudicialTreatmentRecord,
    JudicialTreatmentType,
    SignatureStatus,
    SourceTier,
)
from dharanex.temporal.models import (
    AmendmentOperation,
    AmendmentOperationType,
    LegislativeEvent,
    StatutoryVersion,
    VersionStatus,
)
from dharanex.registry.models import (
    AccessStatus,
    CoverageGapRecord,
    GapReason,
    JurisdictionLevel,
    LegalSource,
    SourceCategory,
)


class ContentObjectRepository:
    """Repository for physical content objects stored in the vault."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, record: ContentObjectRecord) -> None:
        query = """
        INSERT INTO content_objects (sha256, file_size_bytes, mime_type, vault_relative_path, integrity_verified_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(sha256) DO UPDATE SET
            integrity_verified_at = excluded.integrity_verified_at;
        """
        self.conn.execute(
            query,
            (
                record.sha256,
                record.file_size_bytes,
                record.mime_type,
                record.vault_relative_path,
                record.integrity_verified_at,
                record.created_at,
            ),
        )

    def get_by_sha256(self, sha256: str) -> Optional[ContentObjectRecord]:
        cursor = self.conn.execute(
            "SELECT sha256, file_size_bytes, mime_type, vault_relative_path, integrity_verified_at, created_at FROM content_objects WHERE sha256 = ?",
            (sha256.lower(),),
        )
        row = cursor.fetchone()
        if not row:
            return None
        return ContentObjectRecord(
            sha256=row["sha256"],
            file_size_bytes=row["file_size_bytes"],
            mime_type=row["mime_type"],
            vault_relative_path=row["vault_relative_path"],
            integrity_verified_at=row["integrity_verified_at"],
            created_at=row["created_at"],
        )


class AcquisitionRepository:
    """Repository for acquisition provenance events."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def insert(self, record: AcquisitionRecord) -> None:
        query = """
        INSERT INTO acquisition_records (
            id, sha256, source_url, acquisition_timestamp, collector_name,
            collector_version, collection_method, source_tier, http_status,
            http_etag, http_last_modified, license_type, license_terms_url,
            signature_status, signature_evidence, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        sig_ev_json = json.dumps(record.signature_evidence) if record.signature_evidence else None
        self.conn.execute(
            query,
            (
                record.id,
                record.sha256.lower(),
                record.source_url,
                record.acquisition_timestamp,
                record.collector_name,
                record.collector_version,
                record.collection_method,
                record.source_tier.value,
                record.http_status,
                record.http_etag,
                record.http_last_modified,
                record.license_type,
                record.license_terms_url,
                record.signature_status.value,
                sig_ev_json,
                record.created_at,
            ),
        )

    def get_by_sha256(self, sha256: str) -> List[AcquisitionRecord]:
        cursor = self.conn.execute(
            "SELECT * FROM acquisition_records WHERE sha256 = ? ORDER BY acquisition_timestamp DESC",
            (sha256.lower(),),
        )
        records = []
        for row in cursor.fetchall():
            sig_ev = json.loads(row["signature_evidence"]) if row["signature_evidence"] else None
            records.append(
                AcquisitionRecord(
                    id=row["id"],
                    sha256=row["sha256"],
                    source_url=row["source_url"],
                    acquisition_timestamp=row["acquisition_timestamp"],
                    collector_name=row["collector_name"],
                    collector_version=row["collector_version"],
                    collection_method=row["collection_method"],
                    source_tier=SourceTier(row["source_tier"]),
                    http_status=row["http_status"],
                    http_etag=row["http_etag"],
                    http_last_modified=row["http_last_modified"],
                    license_type=row["license_type"],
                    license_terms_url=row["license_terms_url"],
                    signature_status=SignatureStatus(row["signature_status"]),
                    signature_evidence=sig_ev,
                    created_at=row["created_at"],
                )
            )
        return records


class DecisionRepository:
    """Repository for judicial decisions and orders."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def insert(
        self,
        id: str,
        canonical_urn: str,
        court: str,
        doc_type: str,
        year: int,
        case_slug: str,
        decision_date: str,
        decision_type: str,
        ordinal: int = 1,
        sha256: Optional[str] = None,
        authority_status: str = "UNASSESSED",
    ) -> None:
        query = """
        INSERT INTO decisions (
            id, canonical_urn, court, doc_type, year, case_slug,
            decision_date, decision_type, ordinal, sha256, authority_status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        """
        self.conn.execute(
            query,
            (
                id,
                canonical_urn,
                court,
                doc_type,
                year,
                case_slug,
                decision_date,
                decision_type,
                ordinal,
                sha256.lower() if sha256 else None,
                authority_status,
            ),
        )

    def get_by_id(self, id: str) -> Optional[sqlite3.Row]:
        cursor = self.conn.execute("SELECT * FROM decisions WHERE id = ?", (id,))
        return cursor.fetchone()

    def get_by_urn(self, canonical_urn: str) -> Optional[sqlite3.Row]:
        cursor = self.conn.execute("SELECT * FROM decisions WHERE canonical_urn = ?", (canonical_urn,))
        return cursor.fetchone()


class CitationAliasRepository:
    """Repository for scoped citation aliases per D-02."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def insert(self, alias: CitationAlias) -> None:
        query = """
        INSERT INTO citation_aliases (
            id, decision_id, jurisdiction, citation_type,
            citation_raw, citation_normalized, is_primary_external_id,
            source_attribution, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        self.conn.execute(
            query,
            (
                alias.id,
                alias.decision_id,
                alias.jurisdiction.lower(),
                alias.citation_type.value,
                alias.citation_raw,
                alias.citation_normalized,
                1 if alias.is_primary_external_id else 0,
                alias.source_attribution,
                alias.created_at,
            ),
        )

    def get_by_decision(self, decision_id: str) -> List[CitationAlias]:
        cursor = self.conn.execute("SELECT * FROM citation_aliases WHERE decision_id = ?", (decision_id,))
        results = []
        for row in cursor.fetchall():
            results.append(
                CitationAlias(
                    id=row["id"],
                    decision_id=row["decision_id"],
                    jurisdiction=row["jurisdiction"],
                    citation_type=CitationType(row["citation_type"]),
                    citation_raw=row["citation_raw"],
                    citation_normalized=row["citation_normalized"],
                    is_primary_external_id=bool(row["is_primary_external_id"]),
                    source_attribution=row["source_attribution"],
                    created_at=row["created_at"],
                )
            )
        return results

    def get_by_citation(self, jurisdiction: str, citation_normalized: str) -> List[CitationAlias]:
        cursor = self.conn.execute(
            "SELECT * FROM citation_aliases WHERE jurisdiction = ? AND citation_normalized = ?",
            (jurisdiction.lower(), citation_normalized.upper()),
        )
        results = []
        for row in cursor.fetchall():
            results.append(
                CitationAlias(
                    id=row["id"],
                    decision_id=row["decision_id"],
                    jurisdiction=row["jurisdiction"],
                    citation_type=CitationType(row["citation_type"]),
                    citation_raw=row["citation_raw"],
                    citation_normalized=row["citation_normalized"],
                    is_primary_external_id=bool(row["is_primary_external_id"]),
                    source_attribution=row["source_attribution"],
                    created_at=row["created_at"],
                )
            )
        return results


class JudicialTreatmentRepository:
    """Repository for evidence-backed judicial treatments per D-12."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def insert(self, record: JudicialTreatmentRecord) -> None:
        query = """
        INSERT INTO judicial_treatments (
            id, source_decision_id, target_decision_id, treatment_type,
            source_paragraphs, treatment_date, extraction_method,
            verification_status, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        self.conn.execute(
            query,
            (
                record.id,
                record.source_decision_id,
                record.target_decision_id,
                record.treatment_type.value,
                record.source_paragraphs,
                record.treatment_date,
                record.extraction_method,
                record.verification_status,
                record.notes,
                record.created_at,
            ),
        )

    def get_treatments_for_target(self, target_decision_id: str) -> List[JudicialTreatmentRecord]:
        cursor = self.conn.execute(
            "SELECT * FROM judicial_treatments WHERE target_decision_id = ? ORDER BY treatment_date DESC",
            (target_decision_id,),
        )
        results = []
        for row in cursor.fetchall():
            results.append(
                JudicialTreatmentRecord(
                    id=row["id"],
                    source_decision_id=row["source_decision_id"],
                    target_decision_id=row["target_decision_id"],
                    treatment_type=JudicialTreatmentType(row["treatment_type"]),
                    source_paragraphs=row["source_paragraphs"],
                    treatment_date=row["treatment_date"],
                    extraction_method=row["extraction_method"],
                    verification_status=row["verification_status"],
                    notes=row["notes"],
                    created_at=row["created_at"],
                )
            )
        return results

    def get_treatments_by_source(self, source_decision_id: str) -> List[JudicialTreatmentRecord]:
        cursor = self.conn.execute(
            "SELECT * FROM judicial_treatments WHERE source_decision_id = ? ORDER BY treatment_date DESC",
            (source_decision_id,),
        )
        results = []
        for row in cursor.fetchall():
            results.append(
                JudicialTreatmentRecord(
                    id=row["id"],
                    source_decision_id=row["source_decision_id"],
                    target_decision_id=row["target_decision_id"],
                    treatment_type=JudicialTreatmentType(row["treatment_type"]),
                    source_paragraphs=row["source_paragraphs"],
                    treatment_date=row["treatment_date"],
                    extraction_method=row["extraction_method"],
                    verification_status=row["verification_status"],
                    notes=row["notes"],
                    created_at=row["created_at"],
                )
            )
        return results


class QuarantineRepository:
    """Repository for unresolvable or colliding records per D-04."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def insert(self, record: QuarantineRecord) -> None:
        query = """
        INSERT INTO quarantine_records (id, raw_input, reason_code, detected_conflict, created_at)
        VALUES (?, ?, ?, ?, ?)
        """
        self.conn.execute(
            query,
            (
                record.id,
                record.raw_input,
                record.reason_code.value,
                record.detected_conflict,
                record.created_at,
            ),
        )

    def get_all(self) -> List[QuarantineRecord]:
        cursor = self.conn.execute("SELECT * FROM quarantine_records ORDER BY created_at DESC")
        results = []
        for row in cursor.fetchall():
            results.append(
                QuarantineRecord(
                    id=row["id"],
                    raw_input=row["raw_input"],
                    reason_code=QuarantineReason(row["reason_code"]),
                    detected_conflict=row["detected_conflict"],
                    created_at=row["created_at"],
                )
            )
        return results



class LegalSourceRepository:
    """Repository for the National Legal Source Registry per REG-01 and REG-02."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, source: LegalSource) -> None:
        query = """
        INSERT INTO legal_sources (
            id, name, jurisdiction_code, jurisdiction_name, jurisdiction_level,
            category, parent_court, bench_name, base_url, source_tier,
            access_status, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name = excluded.name,
            jurisdiction_code = excluded.jurisdiction_code,
            jurisdiction_name = excluded.jurisdiction_name,
            jurisdiction_level = excluded.jurisdiction_level,
            category = excluded.category,
            parent_court = excluded.parent_court,
            bench_name = excluded.bench_name,
            base_url = excluded.base_url,
            source_tier = excluded.source_tier,
            access_status = excluded.access_status,
            notes = excluded.notes;
        """
        self.conn.execute(
            query,
            (
                source.id,
                source.name,
                source.jurisdiction_code,
                source.jurisdiction_name,
                source.jurisdiction_level.value,
                source.category.value,
                source.parent_court,
                source.bench_name,
                source.base_url,
                source.source_tier,
                source.access_status.value,
                source.notes,
                source.created_at,
            ),
        )

    def _row_to_model(self, row: sqlite3.Row) -> LegalSource:
        return LegalSource(
            id=row["id"],
            name=row["name"],
            jurisdiction_code=row["jurisdiction_code"],
            jurisdiction_name=row["jurisdiction_name"],
            jurisdiction_level=JurisdictionLevel(row["jurisdiction_level"]),
            category=SourceCategory(row["category"]),
            parent_court=row["parent_court"],
            bench_name=row["bench_name"],
            base_url=row["base_url"],
            source_tier=row["source_tier"],
            access_status=AccessStatus(row["access_status"]),
            notes=row["notes"],
            created_at=row["created_at"],
        )

    def get_by_id(self, source_id: str) -> Optional[LegalSource]:
        cursor = self.conn.execute("SELECT * FROM legal_sources WHERE id = ?", (source_id,))
        row = cursor.fetchone()
        return self._row_to_model(row) if row else None

    def get_by_category(self, category: SourceCategory) -> List[LegalSource]:
        cursor = self.conn.execute(
            "SELECT * FROM legal_sources WHERE category = ? ORDER BY name ASC",
            (category.value,),
        )
        return [self._row_to_model(r) for r in cursor.fetchall()]

    def get_by_jurisdiction(self, jurisdiction_code: str) -> List[LegalSource]:
        cursor = self.conn.execute(
            "SELECT * FROM legal_sources WHERE jurisdiction_code = ? ORDER BY name ASC",
            (jurisdiction_code,),
        )
        return [self._row_to_model(r) for r in cursor.fetchall()]

    def get_all(self) -> List[LegalSource]:
        cursor = self.conn.execute("SELECT * FROM legal_sources ORDER BY id ASC")
        return [self._row_to_model(r) for r in cursor.fetchall()]


class CoverageGapRepository:
    """Repository for explicit COVERAGE_GAP records per REG-03."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def insert(self, record: CoverageGapRecord) -> None:
        query = """
        INSERT INTO coverage_gaps (id, source_id, jurisdiction_code, reason, details, detected_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """
        self.conn.execute(
            query,
            (
                record.id,
                record.source_id,
                record.jurisdiction_code,
                record.reason.value,
                record.details,
                record.detected_at,
            ),
        )

    def _row_to_model(self, row: sqlite3.Row) -> CoverageGapRecord:
        return CoverageGapRecord(
            id=row["id"],
            source_id=row["source_id"],
            jurisdiction_code=row["jurisdiction_code"],
            reason=GapReason(row["reason"]),
            details=row["details"],
            detected_at=row["detected_at"],
        )

    def get_by_jurisdiction(self, jurisdiction_code: str) -> List[CoverageGapRecord]:
        cursor = self.conn.execute(
            "SELECT * FROM coverage_gaps WHERE jurisdiction_code = ? ORDER BY detected_at DESC",
            (jurisdiction_code,),
        )
        return [self._row_to_model(r) for r in cursor.fetchall()]

    def get_all(self) -> List[CoverageGapRecord]:
        cursor = self.conn.execute("SELECT * FROM coverage_gaps ORDER BY detected_at DESC")
        return [self._row_to_model(r) for r in cursor.fetchall()]



class LegislativeEventRepository:
    """Repository for legislative milestone events per TEMP-02."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, event: LegislativeEvent) -> None:
        query = """
        INSERT INTO legislative_events (
            id, act_urn, assent_date, gazette_date, enforcement_date,
            gazette_notification_ref, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            assent_date = excluded.assent_date,
            gazette_date = excluded.gazette_date,
            enforcement_date = excluded.enforcement_date,
            gazette_notification_ref = excluded.gazette_notification_ref,
            notes = excluded.notes;
        """
        self.conn.execute(
            query,
            (
                event.id,
                event.act_urn,
                event.assent_date.isoformat() if event.assent_date else None,
                event.gazette_date.isoformat() if event.gazette_date else None,
                event.enforcement_date.isoformat() if event.enforcement_date else None,
                event.gazette_notification_ref,
                event.notes,
                event.created_at,
            ),
        )

    def get_by_id(self, event_id: str) -> Optional[LegislativeEvent]:
        row = self.conn.execute(
            "SELECT * FROM legislative_events WHERE id = ?", (event_id,)
        ).fetchone()
        if not row:
            return None
        from datetime import date
        return LegislativeEvent(
            id=row["id"],
            act_urn=row["act_urn"],
            assent_date=date.fromisoformat(row["assent_date"]) if row["assent_date"] else None,
            gazette_date=date.fromisoformat(row["gazette_date"]) if row["gazette_date"] else None,
            enforcement_date=date.fromisoformat(row["enforcement_date"]) if row["enforcement_date"] else None,
            gazette_notification_ref=row["gazette_notification_ref"],
            notes=row["notes"],
            created_at=row["created_at"],
        )


class StatutoryVersionRepository:
    """Repository for statutory point-in-time versions per TEMP-01."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def upsert(self, version: StatutoryVersion) -> None:
        query = """
        INSERT INTO statutory_versions (
            id, section_urn, act_urn, version_number, valid_from, valid_to,
            status, text, legislative_event_id, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            valid_from = excluded.valid_from,
            valid_to = excluded.valid_to,
            status = excluded.status,
            text = excluded.text,
            legislative_event_id = excluded.legislative_event_id;
        """
        self.conn.execute(
            query,
            (
                version.id,
                version.section_urn,
                version.act_urn,
                version.version_number,
                version.valid_from.isoformat(),
                version.valid_to.isoformat() if version.valid_to else None,
                version.status.value,
                version.text,
                version.legislative_event_id,
                version.created_at,
            ),
        )

    def get_by_section(self, section_urn: str) -> List[StatutoryVersion]:
        from datetime import date
        rows = self.conn.execute(
            "SELECT * FROM statutory_versions WHERE section_urn = ? ORDER BY version_number ASC",
            (section_urn,),
        ).fetchall()
        return [
            StatutoryVersion(
                id=r["id"],
                section_urn=r["section_urn"],
                act_urn=r["act_urn"],
                version_number=r["version_number"],
                valid_from=date.fromisoformat(r["valid_from"]),
                valid_to=date.fromisoformat(r["valid_to"]) if r["valid_to"] else None,
                status=VersionStatus(r["status"]),
                text=r["text"],
                legislative_event_id=r["legislative_event_id"],
                created_at=r["created_at"],
            )
            for r in rows
        ]


class AmendmentOperationRepository:
    """Repository for discrete amendment operations per TEMP-03."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def insert(self, op: AmendmentOperation) -> None:
        query = """
        INSERT INTO amendment_operations (
            id, target_section_urn, amending_act_urn, amending_section_ref,
            operation_type, effective_date, is_retrospective, saving_clause_text,
            resulting_text, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        self.conn.execute(
            query,
            (
                op.id,
                op.target_section_urn,
                op.amending_act_urn,
                op.amending_section_ref,
                op.operation_type.value,
                op.effective_date.isoformat(),
                1 if op.is_retrospective else 0,
                op.saving_clause_text,
                op.resulting_text,
                op.created_at,
            ),
        )

    def get_by_target_section(self, target_section_urn: str) -> List[AmendmentOperation]:
        from datetime import date
        rows = self.conn.execute(
            "SELECT * FROM amendment_operations WHERE target_section_urn = ? ORDER BY effective_date ASC",
            (target_section_urn,),
        ).fetchall()
        return [
            AmendmentOperation(
                id=r["id"],
                target_section_urn=r["target_section_urn"],
                amending_act_urn=r["amending_act_urn"],
                amending_section_ref=r["amending_section_ref"],
                operation_type=AmendmentOperationType(r["operation_type"]),
                effective_date=date.fromisoformat(r["effective_date"]),
                is_retrospective=bool(r["is_retrospective"]),
                saving_clause_text=r["saving_clause_text"],
                resulting_text=r["resulting_text"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
