# Walking Skeleton — DHARANEX

**Phase:** 1 (Foundation, Provenance Vault & Identity Architecture)  
**Generated:** 2026-11-19  

## Capability Proven End-to-End

An operator or automated pipeline can take a raw legal document byte stream, compute its SHA-256 hash, store it in the content-addressed filesystem vault with its `.meta.json` sidecar, generate a deterministic canonical URN and UUIDv5, persist the provenance and entity record in SQLite (WAL mode), and run an offline audit verifying zero network leakage and 100% cryptographic data integrity.

## Architectural Decisions

| Decision | Choice | Rationale |
|---|---|---|
| **Core Runtime** | Python 3.11.x (Windows 11) | High-speed bytecode execution, robust typing, standard library SQLite & hashlib, zero external daemon overhead. |
| **Data Authority** | SQLite (WAL mode, JSON1) | Embedded zero-ops ACID relational database; eliminates server management; scales cleanly on Windows 11. |
| **Raw Document Vault** | Content-Addressed Filesystem (`data/vault/`) | Hybrid hierarchical partition (`{jurisdiction}/{doc_type}/{year}/{sha256[:2]}/{sha256}.{ext}`) guarantees immutability, backup simplicity, and direct filesystem inspection. |
| **Identity Scheme** | Hybrid Model (Canonical URN + UUIDv5) | Self-describing human/graph URNs paired with deterministic UUIDv5 primary keys derived via RFC 4122 namespace. |
| **Citation Harmonization** | Decoupled Aliases Table | Neutral Citation / CNR as primary anchor; all alternate reporter citations (AIR, SCC, SCR) stored in indexed `citation_aliases`. |
| **Composite Grounding** | Tuple `(court, case_type, case_number, year)` | Prevents citation collisions from corrupting canonical identity; routes ambiguities to a quarantine queue. |
| **Air-Gap Quarantine** | Module Isolation + Socket Interception Tests | Restricts network libraries exclusively to `dharanex.collectors`; automated pytest fixtures ensure zero network traffic during offline processing. |
| **Status Decomposition** | Three-Tier Orthogonal Status | Decouples cryptographic file integrity from source authenticity and judicial precedential authority. |

## Stack Touched in Phase 1

- [ ] Project scaffold (`pyproject.toml`, `ruff`, `mypy`, `pytest`)
- [ ] Core Identity module (`dharanex.core.identity`, `dharanex.core.citation`)
- [ ] Filesystem Vault module (`dharanex.vault.manager`, `dharanex.vault.audit`)
- [ ] SQLite persistence & migrations (`dharanex.storage.db`, `dharanex.storage.repositories`)
- [ ] Air-gap quarantine & automated socket verification test suite (`tests/fixtures/airgap.py`)

## Out of Scope (Deferred to Later Slices)

- Full-text lexical search index with FTS5 BM25 (Phase 5).
- Knowledge graph node/edge tables and recursive CTE traversals (Phase 5).
- Temporal statutory versioning and amendment timeline reconstruction (Phase 4).
- PDF layout extraction, text parsing, and OCR fallback (Phase 3).
- Mass collectors and crawlers for 25 High Courts (Phase 2).
- Local LLM inference and embeddings (Phase 2 & Phase 5).

## Subsequent Slice Plan

Each later phase adds one vertical slice on top of this skeleton without altering its architectural decisions:

- **Phase 2: National Source Registry & Extensible Adapter Framework** — Extensible Collector/Parser adapters for 28 States, 8 UTs, SCI, High Courts, and India Code with coverage gap tracking.
- **Phase 3: Canonical Document Modeling & Extraction Engine** — Pydantic schemas, digital PDF extraction (`pdfplumber`), and offline Tesseract OCR fallback.
- **Phase 4: Temporal Legislation & Amendment Engine** — Point-in-time statutory versioning trees and amendment reconstruction.
- **Phase 5: Typed Knowledge Graph & Offline Lexical Search** — SQLite typed graph tables, recursive CTE traversals, citation treatment, and FTS5 BM25 search.
- **Phase 6: End-to-End Vertical Slice & Acceptance Verification** — Pipeline validation on real Supreme Court judgment (e-SCR) and Central Act (India Code).
