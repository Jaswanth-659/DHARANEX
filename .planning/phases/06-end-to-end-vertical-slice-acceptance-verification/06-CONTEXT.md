# Phase 6: End-to-End Vertical Slice & Acceptance Verification - Context

**Gathered:** 2026-12-06  
**Status:** Revised per user refinements — awaiting final approval  

<domain>
## Phase Boundary

Phase 6 validates the complete DHARANEX infrastructure end-to-end using authentic, appropriately licensed primary Indian legal sources (a real Supreme Court judgment and the Arbitration & Conciliation Act, 1996 with its 2015 and 2019 amendments), plus atomic staged SQLite + vault backup/restore verification.

Requirements covered:
- **SLICE-01**: End-to-end acquisition/import, vault preservation, text extraction, validation, and SQLite + graph + FTS5 indexing of a real Supreme Court judgment.
- **SLICE-02**: End-to-end acquisition/import, vault preservation, text extraction, validation, amendment versioning, temporal reconstruction (1996-08-22, 2015-10-23, 2019-08-30), and FTS5 + graph indexing of a real Central Act (Arbitration and Conciliation Act, 1996).
- **BKUP-01**: Staged, manifest-verified, atomic SQLite + raw vault backup and staged, verified restoration leaving active data untouched on failure.

</domain>

<decisions>
## Implementation Decisions

- **D6-01 (No Frontend in Phase 6)**: Phase 6 remains strictly focused on backend vertical slices (`SLICE-01`, `SLICE-02`) and backup/restore (`BKUP-01`), reusing `KnowledgeGraphEngine`, `Fts5SearchEngine`, `TemporalResolver`, `VaultManager`, and `AcquisitionPipeline`.
- **D6-02 (Staged Atomic Backup & Verified Restore)**:
  - Backups write to a staging directory (`backup_staging/`), execute `sqlite3.Connection.backup()`, copy vault files, compute SHA-256 for every file into `backup_manifest.json` with completion flag, verify all staged hashes, and atomically publish to the target backup directory.
  - Restores unpack into `restore_staging/`, verify manifest completeness, run `PRAGMA integrity_check` on SQLite, verify all vault SHA-256 hashes and `run_vault_audit()`, and only then atomically activate over existing data. Any failure leaves active data untouched.
- **D6-03 (Authentic Primary Legal Sources)**: `SLICE-01` and `SLICE-02` use authentic, OGDL-India / Public Domain primary Indian legal source material (real Supreme Court judgment and real Arbitration & Conciliation Act, 1996 statutory text and dates), never synthetic toy substitutes.
- **D6-04 (Verified Statutory Dates)**: Arbitration & Conciliation Act, 1996 Section 34 version tree verified against actual dates: `1996-08-22` (Act 26 of 1996), `2015-10-23` (Act 3 of 2016), and `2019-08-30` (Act 33 of 2019).

</decisions>
