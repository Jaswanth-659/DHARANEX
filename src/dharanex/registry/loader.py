"""DHARANEX National Legal Source Registry Loader.

Loads the declarative seed_sources.json catalog idempotently into SQLite.
"""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
from typing import Optional
from dharanex.registry.models import LegalSource
from dharanex.storage.repositories import LegalSourceRepository

DEFAULT_SEED_PATH = Path(__file__).parent / "seed_sources.json"


def load_seed_registry(
    conn: sqlite3.Connection,
    seed_path: Optional[Path] = None,
) -> int:
    """Load seed legal sources idempotently into SQLite. Returns count of loaded sources."""
    path = Path(seed_path) if seed_path else DEFAULT_SEED_PATH
    with open(path, "r", encoding="utf-8") as f:
        raw_items = json.load(f)

    repo = LegalSourceRepository(conn)
    count = 0
    for item in raw_items:
        source = LegalSource.model_validate(item)
        repo.upsert(source)
        count += 1
    return count
