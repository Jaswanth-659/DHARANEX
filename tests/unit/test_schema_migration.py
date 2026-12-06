"""Unit tests for transactional, versioned, idempotent Phase 1-6 -> Phase 7 SQLite migration."""

from pathlib import Path
import sqlite3
import pytest

from dharanex.storage.db import (
    CURRENT_SCHEMA_VERSION,
    get_database_connection,
    migrate_database,
)


def test_transactional_idempotent_migration_on_populated_pre_phase7_db(tmp_path: Path):
    """Upgrades a populated pre-Phase-7 SQLite DB safely with zero data loss."""
    db_path = tmp_path / "legacy_p6.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")

    # Simulate pre-Phase-7 schema (without edge_evidence or schema_migrations)
    conn.executescript(
        """
        CREATE TABLE content_objects (
            sha256 TEXT PRIMARY KEY,
            file_size_bytes INTEGER NOT NULL,
            mime_type TEXT NOT NULL,
            vault_relative_path TEXT NOT NULL,
            integrity_verified_at TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE acquisition_records (
            id TEXT PRIMARY KEY,
            sha256 TEXT NOT NULL,
            source_url TEXT NOT NULL,
            acquisition_timestamp TEXT NOT NULL,
            collector_name TEXT NOT NULL,
            collector_version TEXT NOT NULL,
            collection_method TEXT NOT NULL,
            source_tier TEXT NOT NULL,
            http_status INTEGER,
            http_etag TEXT,
            http_last_modified TEXT,
            license_type TEXT NOT NULL,
            license_terms_url TEXT,
            signature_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
            signature_evidence TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (sha256) REFERENCES content_objects(sha256)
        );
        CREATE TABLE decisions (
            id TEXT PRIMARY KEY,
            canonical_urn TEXT UNIQUE NOT NULL,
            court TEXT NOT NULL,
            doc_type TEXT NOT NULL,
            year INTEGER NOT NULL,
            case_slug TEXT NOT NULL,
            decision_date TEXT NOT NULL,
            decision_type TEXT NOT NULL,
            ordinal INTEGER NOT NULL DEFAULT 1,
            sha256 TEXT,
            authority_status TEXT NOT NULL DEFAULT 'UNASSESSED',
            created_at TEXT NOT NULL
        );
        CREATE TABLE citation_aliases (
            id TEXT PRIMARY KEY,
            decision_id TEXT NOT NULL,
            jurisdiction TEXT NOT NULL,
            citation_type TEXT NOT NULL,
            citation_raw TEXT NOT NULL,
            citation_normalized TEXT NOT NULL,
            is_primary_external_id INTEGER NOT NULL DEFAULT 0,
            source_attribution TEXT,
            created_at TEXT NOT NULL,
            UNIQUE (jurisdiction, citation_type, citation_normalized, decision_id)
        );
        CREATE TABLE graph_nodes (
            id TEXT PRIMARY KEY,
            node_type TEXT NOT NULL,
            label TEXT NOT NULL,
            canonical_urn TEXT,
            properties_json TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE graph_edges (
            id TEXT PRIMARY KEY,
            source_id TEXT NOT NULL,
            target_id TEXT NOT NULL,
            edge_type TEXT NOT NULL,
            treatment TEXT,
            properties_json TEXT,
            created_at TEXT NOT NULL,
            UNIQUE (source_id, target_id, edge_type)
        );
        CREATE VIRTUAL TABLE fts_documents USING fts5(
            doc_id UNINDEXED, doc_type UNINDEXED, canonical_urn UNINDEXED, title, body
        );
        """
    )

    # Populate pre-Phase-7 records
    sha = "b" * 64
    conn.execute(
        "INSERT INTO content_objects VALUES (?, 1024, 'application/pdf', 'sci/2024/b.pdf', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')",
        (sha,),
    )
    conn.execute(
        "INSERT INTO acquisition_records (id, sha256, source_url, acquisition_timestamp, collector_name, collector_version, collection_method, source_tier, license_type, created_at) "
        "VALUES ('acq-legacy', ?, 'https://scr.sci.gov.in/legacy.pdf', '2026-01-01T00:00:00Z', 'sci', '0.1', 'MANUAL_IMPORT', 'OFFICIAL_PRIMARY', 'OGDL_INDIA', '2026-01-01T00:00:00Z')",
        (sha,),
    )
    conn.execute(
        "INSERT INTO decisions VALUES ('dec-legacy', 'dhnx:in:decision:sci:legacy:2024-01-01:judgment:1', 'sci', 'judgment', 2024, 'legacy', '2024-01-01', 'judgment', 1, ?, 'UNASSESSED', '2026-01-01T00:00:00Z')",
        (sha,),
    )
    conn.execute(
        "INSERT INTO citation_aliases VALUES ('al-legacy', 'dec-legacy', 'sci', 'NEUTRAL_SCI', '2024 INSC 1', '2024 INSC 1', 1, 'sci', '2026-01-01T00:00:00Z')"
    )
    conn.execute(
        "INSERT INTO graph_nodes VALUES ('dec-legacy', 'JUDGMENT', '2024 INSC 1', 'dhnx:in:decision:sci:legacy:2024-01-01:judgment:1', '{}', '2026-01-01T00:00:00Z')"
    )
    conn.execute(
        "INSERT INTO graph_nodes VALUES ('sec-34', 'SECTION', 'Section 34', 'dhnx:in:act:central:1996:26:s34', '{}', '2026-01-01T00:00:00Z')"
    )
    conn.execute(
        "INSERT INTO graph_edges VALUES ('edge-legacy', 'dec-legacy', 'sec-34', 'INTERPRETS', NULL, '{}', '2026-01-01T00:00:00Z')"
    )
    conn.execute(
        "INSERT INTO fts_documents VALUES ('dec-legacy', 'JUDGMENT', 'dhnx:in:decision:sci:legacy:2024-01-01:judgment:1', '2024 INSC 1', 'Arbitration award set aside')"
    )
    conn.commit()
    conn.close()

    # Re-open with get_database_connection and run migrate_database twice (idempotent)
    conn2 = get_database_connection(db_path)
    try:
        applied1 = migrate_database(conn2)
        assert CURRENT_SCHEMA_VERSION in applied1 or len(applied1) >= 1

        applied2 = migrate_database(conn2)
        assert applied2 == []  # Idempotent: second run applies nothing

        # Verify edge_evidence & schema_migrations exist
        tables = {
            r[0]
            for r in conn2.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert "edge_evidence" in tables
        assert "schema_migrations" in tables

        # Verify zero data loss across all legacy tables
        assert conn2.execute("SELECT COUNT(*) FROM content_objects").fetchone()[0] == 1
        assert conn2.execute("SELECT COUNT(*) FROM acquisition_records").fetchone()[0] == 1
        assert conn2.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == 1
        assert conn2.execute("SELECT COUNT(*) FROM citation_aliases").fetchone()[0] == 1
        assert conn2.execute("SELECT COUNT(*) FROM graph_nodes").fetchone()[0] == 2
        assert conn2.execute("SELECT COUNT(*) FROM graph_edges").fetchone()[0] == 1
        assert conn2.execute("SELECT COUNT(*) FROM fts_documents WHERE fts_documents MATCH 'Arbitration'").fetchone()[0] == 1
    finally:
        conn2.close()
