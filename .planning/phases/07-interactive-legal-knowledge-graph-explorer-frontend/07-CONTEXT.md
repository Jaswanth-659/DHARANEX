# Phase 7: Interactive Legal Knowledge Graph Explorer & Frontend - Context

**Gathered:** 2026-12-06  
**Status:** Revised per user refinements — awaiting final approval (blocked on Phase 6 completion)  

<domain>
## Phase Boundary

Phase 7 extends DHARANEX with an interactive, force-directed Legal Knowledge Graph explorer and local-only React/TypeScript frontend backed by SQLite and a `127.0.0.1`-bound FastAPI API.

Requirements covered:
- **GRAPH-03**: Extended `NodeType` and `EdgeType` coverage, separate 1:N `edge_evidence` table linked to `graph_edges`, decoupled judicial treatment & per-evidence verification statuses (`VERIFIED`, `UNVERIFIED_AI`, `AMBIGUOUS`, `AWAITING_REVIEW`), safe schema migration from Phase 1–6 DBs, and bounded filtered neighbourhood queries.
- **API-01**: Local-only FastAPI backend bound strictly to `127.0.0.1` with strict request validation, safe document/provenance access, and localhost-only CORS origin protections.
- **UI-01**: Dark-themed interactive force-directed Legal Knowledge Graph Canvas (`react-force-graph-2d`) with progressive expansion/collapse, distinct node colors & edge styles, honest mixed/unverified edge aggregation, and interactive filters.
- **UI-02**: Complete offline React 18 + TypeScript + Vite frontend workspace with committed `package-lock.json`, comprehensive interaction tests (search, selection, expand/collapse, filters, evidence inspection, empty/sparse/API failure states), and zero external runtime CDN dependencies.
- **HIST-01 / HIST-02**: Main Legal Archive vs. Historical / Old-Law Archive views via DB relationships and filters (zero file duplication), linking judgments to exact historical statutory versions, displaying historical-law indicators and current-vs-historical version comparisons while preserving independent precedential status.

</domain>

<decisions>
## Implementation Decisions

- **D7-01 (Separate 1:N `edge_evidence` Table)**: Create `edge_evidence` linked by foreign key to `graph_edges(id)` supporting multiple evidence records per relationship.
- **D7-02 (Per-Evidence Verification & Honest Aggregation)**: A `VERIFIED` evidence record NEVER promotes or validates other unverified/ambiguous evidence records on the same edge. Edge summaries expose full counts (`verified_count`, `unverified_count`, `ambiguous_count`, `awaiting_review_count`) and `effective_status` (`VERIFIED_ONLY`, `MIXED_EVIDENCE`, `UNVERIFIED_AI`, `AMBIGUOUS`, `AWAITING_REVIEW`, `NO_EVIDENCE`) so the UI never overclaims verification.
- **D7-03 (Safe Phase 1–6 Schema Migration)**: Provide explicit schema migration (`migrate_database(conn)`) upgrading existing Phase 1–6 SQLite DBs without losing any existing entities, edges, citations, or provenance.
- **D7-04 (Localhost `127.0.0.1` Security)**: FastAPI binds exclusively to `127.0.0.1`, validates all path/query inputs via strict Pydantic/FastAPI constraints (SHA-256 hex pattern, bounded `depth`/`limit`, no path traversal), and restricts CORS strictly to `http://127.0.0.1:*` and `http://localhost:*`.
- **D7-05 (Reproducible Offline Frontend)**: Commit `frontend/package-lock.json` and bundle static assets to `frontend/dist/` with zero external CDNs.

</decisions>
