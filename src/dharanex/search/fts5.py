"""DHARANEX SQLite FTS5 BM25 Offline Full-Text Search Engine (SEARCH-01)."""

from __future__ import annotations

import sqlite3
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class SearchHit(BaseModel):
    """Ranked lexical search result from SQLite FTS5."""

    model_config = ConfigDict(frozen=True)

    doc_id: str
    doc_type: str
    canonical_urn: Optional[str] = None
    title: str
    snippet: str
    bm25_score: float


class Fts5SearchEngine:
    """Offline full-text search with native SQLite FTS5 BM25 ranking."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def index_document(
        self,
        doc_id: str,
        doc_type: str,
        title: str,
        body: str,
        canonical_urn: Optional[str] = None,
    ) -> None:
        """Index or replace a document in the FTS5 virtual table."""
        self.conn.execute("DELETE FROM fts_documents WHERE doc_id = ?", (doc_id,))
        self.conn.execute(
            "INSERT INTO fts_documents (doc_id, doc_type, canonical_urn, title, body) VALUES (?, ?, ?, ?, ?)",
            (doc_id, doc_type, canonical_urn, title, body),
        )

    def search(
        self,
        query: str,
        doc_type: Optional[str] = None,
        limit: int = 20,
    ) -> List[SearchHit]:
        """Execute an offline BM25-ranked FTS5 search."""
        if doc_type:
            sql = """
            SELECT
                doc_id,
                doc_type,
                canonical_urn,
                title,
                snippet(fts_documents, 4, '[', ']', '...', 16) AS snippet,
                bm25(fts_documents) AS score
            FROM fts_documents
            WHERE fts_documents MATCH ? AND doc_type = ?
            ORDER BY score ASC
            LIMIT ?;
            """
            rows = self.conn.execute(sql, (query, doc_type, limit)).fetchall()
        else:
            sql = """
            SELECT
                doc_id,
                doc_type,
                canonical_urn,
                title,
                snippet(fts_documents, 4, '[', ']', '...', 16) AS snippet,
                bm25(fts_documents) AS score
            FROM fts_documents
            WHERE fts_documents MATCH ?
            ORDER BY score ASC
            LIMIT ?;
            """
            rows = self.conn.execute(sql, (query, limit)).fetchall()

        return [
            SearchHit(
                doc_id=r["doc_id"],
                doc_type=r["doc_type"],
                canonical_urn=r["canonical_urn"],
                title=r["title"],
                snippet=r["snippet"] or "",
                bm25_score=float(r["score"]),
            )
            for r in rows
        ]
