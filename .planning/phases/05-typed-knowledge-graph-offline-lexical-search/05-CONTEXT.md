# Phase 5: Typed Knowledge Graph & Offline Lexical Search - Context

**Gathered:** 2026-12-06  
**Status:** Ready for execution  

<domain>
## Phase Boundary

Phase 5 implements clean repository abstractions (`STORE-02`), an embedded SQLite typed node/edge knowledge graph with bounded recursive CTE traversals (`GRAPH-01`, `GRAPH-02`), statutory/judicial citation extraction and treatment classification (`CITE-01`, `CITE-02`), and high-speed offline lexical search with SQLite FTS5 BM25 ranking (`SEARCH-01`).

Requirements covered:
- **GRAPH-01**: Typed node/edge graph in SQLite (`Court`, `Judge`, `Judgment`, `Act`, `Section`, `Amendment`, `Party`) and (`DECIDED_BY`, `CITES`, `AMENDS`, `REPEALS`, `INTERPRETS`).
- **GRAPH-02**: Bounded recursive graph traversal via SQLite `WITH RECURSIVE` CTEs with cycle prevention and max depth.
- **CITE-01**: Citation extraction from judgment text and resolution to canonical graph entities.
- **CITE-02**: Judicial treatment classification (`CITES_NEUTRAL`, `AFFIRMED`, `DISTINGUISHED`, `DOUBTED`, `OVERRULED`) on graph edges/records.
- **STORE-01**: SQLite WAL mode canonical storage (established in Phase 1).
- **STORE-02**: Clean repository protocol interfaces isolating storage operations for future backend portability.
- **SEARCH-01**: Offline FTS5 BM25 full-text search across judgments, acts, and sections.

</domain>
