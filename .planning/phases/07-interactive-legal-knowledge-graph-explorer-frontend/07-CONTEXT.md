# Phase 7: Interactive Legal Knowledge Graph Explorer & Frontend - Context

**Gathered:** 2026-12-06  
**Status:** Ready for approval (blocked on Phase 6 completion)  

<domain>
## Phase Boundary

Phase 7 extends DHARANEX with an interactive, force-directed Legal Knowledge Graph explorer and local-only React/TypeScript frontend backed by SQLite and a `127.0.0.1`-bound FastAPI API.

Requirements covered:
- **GRAPH-03**: Extended `NodeType` and `EdgeType` coverage, separate 1:N `edge_evidence` table linked to `graph_edges`, decoupled judicial treatment & verification statuses (`VERIFIED`, `UNVERIFIED_AI`, `AMBIGUOUS`, `AWAITING_REVIEW`), and bounded filtered neighbourhood queries.
- **API-01**: Local-only FastAPI backend bound strictly to `127.0.0.1` exposing entity search, bounded neighbourhood queries, node detail aggregation, edge evidence retrieval, and provenance endpoints.
- **UI-01**: Dark-themed interactive force-directed Legal Knowledge Graph Canvas (`react-force-graph-2d`) with progressive expand/collapse, distinct node colors & edge styles, and interactive filters.
- **UI-02**: Complete offline React 18 + TypeScript + Vite frontend workspace (search bar, node inspector, edge evidence drawer, provenance inspection, loading/empty/error/no-results states) with zero runtime CDN or external network dependencies.

</domain>

<decisions>
## Implementation Decisions

- **D7-01 (Separate 1:N `edge_evidence` Table)**: Create `edge_evidence` linked by foreign key to `graph_edges(id)` supporting multiple evidence records per relationship (`source_paragraph`, `relevant_passage`, `extraction_method`, `extractor_version`, `confidence`, `verification_status`, `applicable_date`, `jurisdiction`, `source_sha256`).
- **D7-02 (Relationship vs. Judicial Treatment Separation)**: `CITES` never implies `FOLLOWS` or `SUPPORTS`. Relationship types (`CITES`, `FOLLOWS`, `APPLIES`, `DISTINGUISHES`, `OVERRULES`, `REVERSES`, `AFFIRMS`, `AMENDS`, `REPEALS`, `INTERPRETS`, `SUPPORTS`, `CONTRADICTS`, `CONTAINS`, `RAISES`, `DECIDED_BY`, `PART_OF`) are stored explicitly and backed by evidence, with `verification_status` (`VERIFIED`, `UNVERIFIED_AI`, `AMBIGUOUS`, `AWAITING_REVIEW`) visually distinguished in both API and UI.
- **D7-03 (Canonical SQLite Authority)**: Reuse SQLite, existing repositories, `KnowledgeGraphEngine`, `Fts5SearchEngine`, `TemporalResolver`, and `VaultManager`. No parallel graph database.
- **D7-04 (Localhost `127.0.0.1` Loopback Boundary)**: FastAPI binds exclusively to `127.0.0.1`. `dharanex.api` passes `verify_import_boundaries` (zero outbound HTTP client imports). Built frontend (`frontend/dist/`) is served locally with zero external CDNs.
- **D7-05 (Honest Sparse & Dense Rendering)**: Never fabricate legal entities, citations, or statistics. Sparse graphs render cleanly with explicit empty/sparse guidance; test fixtures stay strictly isolated in test suites.

</decisions>
