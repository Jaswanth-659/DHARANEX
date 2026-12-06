# Phase 6: End-to-End Vertical Slice & Acceptance Verification - Context

**Gathered:** 2026-12-06  
**Status:** Ready for approval  

<domain>
## Phase Boundary

Phase 6 validates the complete DHARANEX infrastructure end-to-end using representative primary Indian legal sources (a Supreme Court judgment and an amended Central Act), plus atomic SQLite + vault backup/restore verification.

Requirements covered:
- **SLICE-01**: End-to-end acquisition/import, vault preservation, text extraction, validation, and SQLite + graph indexing of a Supreme Court judgment.
- **SLICE-02**: End-to-end acquisition/import, vault preservation, text extraction, validation, amendment versioning, temporal reconstruction, and FTS5 + graph indexing of a Central Act (India Code) with amendment history.
- **BKUP-01**: Atomic SQLite (`.backup()` WAL-safe) + raw vault backup and restoration with SHA-256 cryptographic verification.

</domain>

<decisions>
## Implementation Decisions

- **D6-01 (No Frontend in Phase 6)**: Phase 6 remains strictly focused on backend vertical slices (`SLICE-01`, `SLICE-02`) and backup/restore (`BKUP-01`), reusing `KnowledgeGraphEngine`, `Fts5SearchEngine`, `TemporalResolver`, `VaultManager`, and `AcquisitionPipeline`.
- **D6-02 (WAL-Safe Backup & Restore)**: Use SQLite's native online `sqlite3.Connection.backup()` API plus vault directory copy + `run_vault_audit()` verification on restored targets so WAL journals are never left inconsistent.
- **D6-03 (100% Offline Acceptance)**: All Phase 6 acceptance tests run under `enforce_air_gap` and `verify_import_boundaries`.

</decisions>
