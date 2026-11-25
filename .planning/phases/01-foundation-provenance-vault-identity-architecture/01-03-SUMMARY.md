---
phase: 01-foundation-provenance-vault-identity-architecture
plan: 03
subsystem: storage
tags: [sqlite, wal-mode, provenance, judicial-treatment, airgap, dns-interception, ast-linter]

requires:
  - phase: 01-foundation-provenance-vault-identity-architecture
    provides: Identity engine (01-01) and Content-Addressed Vault (01-02)
provides:
  - Canonical SQLite relational metadata authority operating in WAL mode
  - Separate content_objects and acquisition_records schema preserving 1:N provenance
  - Evidence-backed judicial_treatments table decoupled from document lifecycle enums
  - Scoped citation_aliases table enforcing (jurisdiction, citation_type, citation_normalized, decision_id) uniqueness
  - Three-layer status separation (integrity_verified, source_tier, signature_status) with UNASSESSED authority
  - Air-gap quarantine enforcement with AST import boundary linter and socket/DNS interception fixtures
  - End-to-end offline vertical slice integration test
affects:
  - phase-2-collectors
  - phase-3-parsers
  - phase-4-temporal
  - phase-5-knowledge-graph

tech-stack:
  added:
    - sqlite3 (stdlib WAL mode)
    - ast (stdlib boundary verification)
  patterns:
    - SQLite WAL mode with PRAGMA foreign_keys=ON and busy_timeout=5000
    - Repository pattern for typed ACID persistence
    - AST import scanning isolating network calls strictly to dharanex.collectors
    - Pytest monkeypatching blocking socket.connect, create_connection, getaddrinfo, and gethostbyname

key-files:
  created:
    - src/dharanex/core/provenance.py
    - src/dharanex/core/airgap.py
    - src/dharanex/storage/__init__.py
    - src/dharanex/storage/db.py
    - src/dharanex/storage/schema.sql
    - src/dharanex/storage/repositories.py
    - tests/fixtures/__init__.py
    - tests/fixtures/airgap.py
    - tests/unit/test_provenance.py
    - tests/unit/test_storage.py
    - tests/unit/test_airgap.py
    - tests/integration/__init__.py
    - tests/integration/test_phase1_pipeline.py

key-decisions:
  - "D-05: Separated content_objects from acquisition_records in SQLite schema"
  - "D-08 & D-09: Quarantined network imports to collectors/ and verified via socket + DNS interception"
  - "D-11: Decoupled source_tier, signature_status, and UNASSESSED authority status"
  - "D-12: Modeled judicial treatment as relational evidence in judicial_treatments table"
  - "D-13: SQLite in WAL mode as the sole canonical relational authority"

requirements-completed:
  - PROV-02
  - PROV-03
  - AIR-01
  - STORE-01

duration: 15min
completed: 2026-11-25
---

# Plan 01-03 Summary: Canonical Storage, Provenance & Air-Gap Quarantine

**SQLite WAL-mode canonical authority, decoupled provenance and judicial treatment models, air-gap socket/DNS safeguards, and end-to-end vertical slice integration pipeline verified completely offline.**

## Performance

- **Duration:** 15 min
- **Tasks:** 3 completed
- **Tests:** 12 new tests passed (39 passed across complete Phase 1 suite)
- **Files created:** 13

## Accomplishments

1. **Provenance Models & SQLite WAL Authority (Task 1):**
   - Implemented `SourceTier`, `SignatureStatus`, `AuthorityStatus`, `JudicialTreatmentType`, `ContentObjectRecord`, `AcquisitionRecord`, and `JudicialTreatmentRecord` in `src/dharanex/core/provenance.py`.
   - Built `schema.sql`, `db.py`, and typed repositories (`ContentObjectRepository`, `AcquisitionRepository`, `DecisionRepository`, `CitationAliasRepository`, `JudicialTreatmentRepository`, `QuarantineRepository`).
   - Configured SQLite WAL mode with `PRAGMA foreign_keys = ON`.

2. **Air-Gap Quarantine & DNS/Socket Interception (Task 2):**
   - Implemented `verify_import_boundaries` in `src/dharanex/core/airgap.py` using Python `ast` to ensure zero network imports outside `dharanex.collectors`.
   - Built `enforce_air_gap` pytest fixture in `tests/fixtures/airgap.py` blocking `socket.socket.connect`, `socket.create_connection`, `socket.getaddrinfo`, and `socket.gethostbyname` while setting `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, and `DO_NOT_TRACK=1`.

3. **End-to-End Integration Pipeline (Task 3):**
   - Built `tests/integration/test_phase1_pipeline.py` proving the complete vertical slice (vault storage, byte deduplication, 1:N acquisition provenance, sidecars, internal URN/UUIDv5, scoped citation aliases, judicial treatments, and stream-based vault audit) runs 100% offline.

## Task Commits

1. **Task 1, 2 & 3:** `c8b31a0` (feat(storage,airgap): implement WAL SQLite authority, decoupled provenance, and air-gap safeguards)

## Deviations from Plan

- Placed air-gap unit tests in `tests/unit/test_airgap.py` alongside `tests/fixtures/airgap.py` for clean fixture reuse across unit and integration tests.
