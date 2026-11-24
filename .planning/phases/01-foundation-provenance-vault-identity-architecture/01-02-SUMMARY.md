---
phase: 01-foundation-provenance-vault-identity-architecture
plan: 02
subsystem: vault
tags: [content-addressed-storage, sha256, sidecar, audit, bitrot-detection, windows-atomic-write]

requires:
  - phase: 01-foundation-provenance-vault-identity-architecture
    provides: Canonical entity identity and Indian citation normalizer (01-01)
provides:
  - Content-addressed raw document filesystem vault organized by jurisdiction/doc_type/year/sha256[:2]/sha256.ext
  - Streaming SHA-256 computation and byte-level deduplication
  - Windows atomic file writes via temporary files and os.replace
  - Reproducible .meta.json metadata sidecar exporter and loader
  - Stream-based vault integrity audit engine detecting bitrot, missing sidecars, orphaned sidecars, and metadata discrepancies
affects:
  - 01-03-PLAN
  - collectors
  - downstream-storage
  - audit-tools

tech-stack:
  added:
    - hashlib (stdlib)
    - tempfile (stdlib)
  patterns:
    - Content-addressed layout: data/vault/{jurisdiction}/{doc_type}/{year}/{sha256[:2]}/{sha256}.{ext}
    - Windows-safe atomic writes on same volume using os.replace
    - Reproducible metadata sidecars alongside raw payloads
    - Memory-bounded streaming audit without loading entire payloads into RAM

key-files:
  created:
    - src/dharanex/vault/__init__.py
    - src/dharanex/vault/manager.py
    - src/dharanex/vault/sidecar.py
    - src/dharanex/vault/audit.py
    - tests/unit/test_vault.py
    - tests/unit/test_vault_audit.py

key-decisions:
  - "D-05: Content objects separated from acquisition records; deduplicated on disk by SHA-256"
  - "D-06: Sidecars (.meta.json) are reproducible exports from SQLite canonical metadata, not competing authorities"
  - "D-07: Stream-based audit engine detects bitrot and metadata discrepancies without silently overwriting"
  - "D-14: Structured licensing (OGDL-India, Public Domain) and digital signature metadata preserved in sidecars"

requirements-completed:
  - PROV-01
  - VAULT-01
  - VAULT-02
  - VAULT-03

duration: 15min
completed: 2026-11-22
---

# Plan 01-02 Summary: Content-Addressed Vault, Sidecar & Audit Engine

**Content-addressed local filesystem vault, reproducible metadata sidecar engine, and stream-based integrity audit tool implemented with byte-level deduplication and Windows atomic writes.**

## Performance

- **Duration:** 15 min
- **Tasks:** 2 completed
- **Tests:** 12 passed (27 passed across test suite)
- **Files created:** 6

## Accomplishments

1. **Content-Addressed Vault Manager (Task 1):**
   - Implemented `VaultManager` providing `store_content_object` and `retrieve_content_object` in `src/dharanex/vault/manager.py`.
   - Partitioned vault directory structure strictly as `data/vault/{jurisdiction}/{doc_type}/{year}/{sha256[:2]}/{sha256}.{ext}` per D-05.
   - Implemented streaming SHA-256 chunk calculations (`compute_sha256`) and content deduplication: identical bytes stored multiple times reuse existing files without overwriting.
   - Guaranteed atomic replacement on Windows using temporary files on the same target volume (`tempfile.NamedTemporaryFile` + `os.replace`).
   - Added path traversal protection rejecting `..`, `/`, `\`, and null bytes.

2. **Reproducible Sidecar Engine & Stream-Based Audit Tool (Task 2):**
   - Implemented `DocumentSidecar`, `export_sidecar`, and `load_sidecar` in `src/dharanex/vault/sidecar.py`, capturing licensing terms, acquisition parameters, and digital signature status per D-06 and D-14.
   - Implemented `run_vault_audit` in `src/dharanex/vault/audit.py` streaming through the vault directory tree.
   - Successfully detects bitrot/tampered payloads (`HASH_MISMATCH`), missing sidecars (`MISSING_SIDECAR`), orphaned sidecars (`ORPHANED_SIDECAR`), and discrepancies between sidecars and canonical database records (`METADATA_DISCREPANCY`).

## Task Commits

1. **Task 1 & Task 2:** `8b3cb37` (feat(vault): implement content-addressed vault, reproducible sidecars, and integrity audit)

## Deviations from Plan

- None: plan executed exactly as specified with all tests passing.
