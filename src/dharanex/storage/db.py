"""DHARANEX SQLite WAL-Mode Database Connection & Initialization.

Enforces SQLite as the single canonical relational authority per D-13,
operating with zero background daemon overhead, WAL mode, and ACID compliance.
"""

from __future__ import annotations

import os
from pathlib import Path
import sqlite3
from typing import Union


def get_database_connection(db_path: Union[Path, str] = "data/dharanex.db") -> sqlite3.Connection:
    """Open a SQLite database connection configured in WAL mode with foreign keys enabled."""
    path = Path(db_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(
        database=str(path),
        timeout=10.0,
        isolation_level=None,  # Autocommit mode by default; manual transactions with BEGIN/COMMIT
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
