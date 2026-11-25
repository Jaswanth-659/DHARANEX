"""Unit tests for SQLite WAL storage layer and repositories."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import pytest
from dharanex.core.citation import CitationAlias, CitationType, QuarantineReason, QuarantineRecord
from dharanex.core.provenance import (
    AcquisitionRecord,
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
    QuarantineRepository,
)


@pytest.fixture
def db_conn(tmp_path: Path):
    """Create a temporary initialized SQLite WAL database."""
    db_path = tmp_path / "test_dharanex.db"
    conn = get_database_connection(db_path)
    initialize_schema(conn)
    yield conn
    conn.close()


def test_sqlite_wal_mode(db_conn: sqlite3.Connection):
    """Database connection executes with PRAGMA journal_mode=WAL and foreign_keys=ON per D-13."""
    cursor = db_conn.cursor()
    cursor.execute("PRAGMA journal_mode;")
    mode = cursor.fetchone()[0]
    assert mode.upper() == "WAL"

    cursor.execute("PRAGMA foreign_keys;")
    fk = cursor.fetchone()[0]
    assert fk == 1


def test_separate_content_and_acquisition_records(db_conn: sqlite3.Connection):
    """Storing two acquisitions for identical file bytes creates one content object and two distinct acquisition records per D-05."""
    content_repo = ContentObjectRepository(db_conn)
    acq_repo = AcquisitionRepository(db_conn)

    sha256 = "23a1ec6b48f04c9fb8a4b787e081550bdf213fb45ba4044e4bca462f490529c1"
    now_iso = datetime.now(timezone.utc).isoformat()

    content_rec = ContentObjectRecord(
        sha256=sha256,
        file_size_bytes=2048,
        mime_type="application/pdf",
        vault_relative_path="sci/judgment/2024/23/23a1ec6b.pdf",
        integrity_verified_at=now_iso,
        created_at=now_iso,
    )
    content_repo.upsert(content_rec)

    # First acquisition from Supreme Court portal
    acq1 = AcquisitionRecord(
        id="acq-1",
        sha256=sha256,
        source_url="https://sci.gov.in/judgment/123.pdf",
        acquisition_timestamp=now_iso,
        collector_name="sci_collector",
        collector_version="0.1.0",
        collection_method="DIRECT_DOWNLOAD",
        source_tier=SourceTier.OFFICIAL_PRIMARY,
        license_type="OGDL_INDIA",
    )
    acq_repo.insert(acq1)

    # Second acquisition from an official mirror or archive with identical file bytes
    acq2 = AcquisitionRecord(
        id="acq-2",
        sha256=sha256,
        source_url="https://archive.gov.in/judgment/123.pdf",
        acquisition_timestamp=now_iso,
        collector_name="archive_collector",
        collector_version="0.1.0",
        collection_method="DIRECT_DOWNLOAD",
        source_tier=SourceTier.VERIFIED_PUBLIC_ARCHIVE,
        license_type="OGDL_INDIA",
    )
    acq_repo.insert(acq2)

    # Check content table has 1 record and acquisition table has 2 records
    saved_content = content_repo.get_by_sha256(sha256)
    assert saved_content is not None
    assert saved_content.file_size_bytes == 2048

    acquisitions = acq_repo.get_by_sha256(sha256)
    assert len(acquisitions) == 2
    urls = {a.source_url for a in acquisitions}
    assert "https://sci.gov.in/judgment/123.pdf" in urls
    assert "https://archive.gov.in/judgment/123.pdf" in urls


def test_scoped_citation_alias_uniqueness(db_conn: sqlite3.Connection):
    """Allows identical normalized citation across different decisions/jurisdictions while enforcing scoped uniqueness per D-02."""
    decision_repo = DecisionRepository(db_conn)
    content_repo = ContentObjectRepository(db_conn)
    alias_repo = CitationAliasRepository(db_conn)

    sha = "23a1ec6b48f04c9fb8a4b787e081550bdf213fb45ba4044e4bca462f490529c1"
    now_iso = datetime.now(timezone.utc).isoformat()
    content_repo.upsert(
        ContentObjectRecord(
            sha256=sha,
            file_size_bytes=100,
            mime_type="application/pdf",
            vault_relative_path="test/path",
            integrity_verified_at=now_iso,
            created_at=now_iso,
        )
    )

    # Insert two decisions
    decision_repo.insert(
        id="dec-1",
        canonical_urn="dhnx:in:decision:sci:ca_1_2024:2024-01-01:judgment:1",
        court="sci",
        doc_type="judgment",
        year=2024,
        case_slug="ca_1_2024",
        decision_date="2024-01-01",
        decision_type="judgment",
        ordinal=1,
        sha256=sha,
    )
    decision_repo.insert(
        id="dec-2",
        canonical_urn="dhnx:in:decision:sci:ca_2_2024:2024-01-02:judgment:1",
        court="sci",
        doc_type="judgment",
        year=2024,
        case_slug="ca_2_2024",
        decision_date="2024-01-02",
        decision_type="judgment",
        ordinal=1,
        sha256=sha,
    )

    # Both link to the same reporter citation (e.g. joint judgment or reporter misprint)
    alias1 = CitationAlias(
        id="alias-1",
        decision_id="dec-1",
        jurisdiction="sci",
        citation_type=CitationType.REPORTER_AIR,
        citation_raw="AIR 2024 SC 100",
        citation_normalized="AIR 2024 SC 100",
        is_primary_external_id=False,
    )
    alias2 = CitationAlias(
        id="alias-2",
        decision_id="dec-2",
        jurisdiction="sci",
        citation_type=CitationType.REPORTER_AIR,
        citation_raw="AIR 2024 SC 100",
        citation_normalized="AIR 2024 SC 100",
        is_primary_external_id=False,
    )
    alias_repo.insert(alias1)
    alias_repo.insert(alias2)  # Should succeed because decision_id is different

    # But re-inserting exact same alias for dec-1 should fail scoped uniqueness
    duplicate_alias = CitationAlias(
        id="alias-3",
        decision_id="dec-1",
        jurisdiction="sci",
        citation_type=CitationType.REPORTER_AIR,
        citation_raw="AIR 2024 SC 100",
        citation_normalized="AIR 2024 SC 100",
        is_primary_external_id=False,
    )
    with pytest.raises(sqlite3.IntegrityError):
        alias_repo.insert(duplicate_alias)


def test_judicial_treatment_storage(db_conn: sqlite3.Connection):
    """Store and query judicial treatment relational records."""
    decision_repo = DecisionRepository(db_conn)
    content_repo = ContentObjectRepository(db_conn)
    treatment_repo = JudicialTreatmentRepository(db_conn)

    sha = "23a1ec6b48f04c9fb8a4b787e081550bdf213fb45ba4044e4bca462f490529c1"
    now_iso = datetime.now(timezone.utc).isoformat()
    content_repo.upsert(
        ContentObjectRecord(
            sha256=sha,
            file_size_bytes=100,
            mime_type="application/pdf",
            vault_relative_path="test/path",
            integrity_verified_at=now_iso,
            created_at=now_iso,
        )
    )

    decision_repo.insert(
        id="dec-2024",
        canonical_urn="dhnx:in:decision:sci:ca_100_2024:2024-03-01:judgment:1",
        court="sci",
        doc_type="judgment",
        year=2024,
        case_slug="ca_100_2024",
        decision_date="2024-03-01",
        decision_type="judgment",
        ordinal=1,
        sha256=sha,
    )
    decision_repo.insert(
        id="dec-1973",
        canonical_urn="dhnx:in:decision:sci:ca_50_1973:1973-04-24:judgment:1",
        court="sci",
        doc_type="judgment",
        year=1973,
        case_slug="ca_50_1973",
        decision_date="1973-04-24",
        decision_type="judgment",
        ordinal=1,
        sha256=sha,
    )

    record = JudicialTreatmentRecord(
        id="jt-1",
        source_decision_id="dec-2024",
        target_decision_id="dec-1973",
        treatment_type=JudicialTreatmentType.DISTINGUISHED,
        source_paragraphs="para 25",
        treatment_date="2024-03-01",
        extraction_method="MANUAL_EDITORIAL",
        verification_status="EDITORIALLY_CONFIRMED",
        notes="Distinguished on facts",
    )
    treatment_repo.insert(record)

    treatments = treatment_repo.get_treatments_for_target("dec-1973")
    assert len(treatments) == 1
    assert treatments[0].treatment_type == JudicialTreatmentType.DISTINGUISHED
    assert treatments[0].source_decision_id == "dec-2024"


def test_quarantine_repository(db_conn: sqlite3.Connection):
    """Inserts and retrieves quarantined records with reason codes without polluting canonical tables."""
    repo = QuarantineRepository(db_conn)
    q = QuarantineRecord(
        id="q-1",
        raw_input="2024 UNKNOWN 999",
        reason_code=QuarantineReason.UNPARSEABLE_FORMAT,
        detected_conflict="Unknown court citation",
    )
    repo.insert(q)

    records = repo.get_all()
    assert len(records) == 1
    assert records[0].id == "q-1"
    assert records[0].reason_code == QuarantineReason.UNPARSEABLE_FORMAT
