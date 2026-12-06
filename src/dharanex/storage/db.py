"""DHARANEX SQLite WAL-Mode Database Connection & Transactional Migrations.

Enforces SQLite as the single canonical relational authority per D-13,
operating with zero background daemon overhead, WAL mode, ACID compliance,
and versioned idempotent schema migrations.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import List, Union

CURRENT_SCHEMA_VERSION = "0002_phase7_edge_evidence"


def get_database_connection(db_path: Union[Path, str] = "data/dharanex.db") -> sqlite3.Connection:
    """Open a SQLite database connection configured in WAL mode with foreign keys enabled."""
    path = Path(db_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(
        database=str(path),
        timeout=10.0,
        isolation_level=None,  # Autocommit mode by default; manual transactions with BEGIN/COMMIT
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row

    # Execute mandatory PRAGMAs
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA synchronous = NORMAL;")

    return conn


def initialize_schema(conn: sqlite3.Connection) -> None:
    """Initialize or migrate the database schema from schema.sql."""
    schema_path = Path(__file__).parent / "schema.sql"
    with open(schema_path, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn.executescript(schema_sql)
    migrate_database(conn)


def migrate_database(conn: sqlite3.Connection) -> List[str]:
    """Run transactional, versioned, idempotent schema migrations.

    Returns the list of migration versions newly applied during this call.
    Safe on populated pre-Phase-7 SQLite databases (preserves all existing rows).
    """
    applied_now: List[str] = []

    migrations = [
        (
            "0001_schema_migrations_bootstrap",
            "Create schema_migrations tracking table",
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );
            """,
        ),
        (
            CURRENT_SCHEMA_VERSION,
            "Add 1:N edge_evidence table and verification indexes",
            """
            CREATE TABLE IF NOT EXISTS edge_evidence (
                id TEXT PRIMARY KEY,
                edge_id TEXT NOT NULL,
                source_paragraph TEXT,
                relevant_passage TEXT,
                extraction_method TEXT NOT NULL,
                extractor_version TEXT NOT NULL DEFAULT '0.1.0',
                confidence REAL NOT NULL DEFAULT 0.0,
                verification_status TEXT NOT NULL DEFAULT 'AWAITING_REVIEW',
                applicable_date TEXT,
                jurisdiction TEXT,
                source_sha256 TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (edge_id) REFERENCES graph_edges(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_edge_evidence_edge ON edge_evidence(edge_id);
            CREATE INDEX IF NOT EXISTS idx_edge_evidence_status ON edge_evidence(verification_status);
            """,
        ),
    ]

    conn.execute("BEGIN IMMEDIATE;")
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );
            """
        )
        existing = {
            row[0]
            for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
        }
        now_iso = datetime.now(timezone.utc).isoformat()
        for version, desc, sql_block in migrations:
            if version in existing:
                continue
            for stmt in sql_block.strip().split(";"):
                s = stmt.strip()
                if s:
                    conn.execute(s + ";")
            conn.execute(
                "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?)",
                (version, desc, now_iso),
            )
            applied_now.append(version)
        conn.execute("COMMIT;")
    except Exception:
        conn.execute("ROLLBACK;")
        raise

    return applied_now
