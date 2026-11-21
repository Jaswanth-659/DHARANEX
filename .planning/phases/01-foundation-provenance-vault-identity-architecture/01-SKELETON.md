# Walking Skeleton — DHARANEX

**Phase:** 1 (Foundation, Provenance Vault & Identity Architecture)  
**Generated:** 2026-11-19  
**Last Revised:** 2026-11-19 (Architectural Corrections Applied)

## Capability Proven End-to-End

An operator or automated pipeline can take a raw legal document byte stream, compute its SHA-256 hash, store it in the content-addressed filesystem vault with its reproducible `.meta.json` sidecar, generate an internal legal decision identity and derived deterministic UUIDv5, register external citation aliases with scoped uniqueness, persist the content object, acquisition provenance, and legal decision record in SQLite (WAL mode), and run an offline audit verifying zero network leakage and 100% cryptographic data integrity.

## Architectural Decisions

| Decision | Choice | Rationale |
|---|---|---|
| **Core Runtime** | Python 3.11.x (Windows 11) | High-speed bytecode execution, robust typing, standard library SQLite & hashlib, zero external daemon overhead. |
| **Data Authority** | SQLite (WAL mode, JSON1) | Embedded zero-ops ACID relational database; sole canonical authority; sidecars are reproducible exports. |
| **Raw Content Store** | Content-Addressed Filesystem (`data/vault/`) | Hybrid hierarchical partition (`{jurisdiction}/{doc_type}/{year}/{sha256[:2]}/{sha256}.{ext}`) guarantees immutability, backup simplicity, and direct filesystem inspection. |
| **Content vs Acquisition Separation** | Distinct `content_objects` and `acquisition_records` | Content is deduplicated by SHA-256 without discarding independent acquisition events, URLs, or licensing provenance. |
| **Internal Identity vs External Citations** | Stable Internal Decision Key (`court:case:date:type:ordinal`) | Neutral citations and CNRs are external aliases; CNRs identify cases, not specific judgments; internal UUIDv5 derives from internal legal key. |
| **Citation Harmonization** | Scoped Citation Aliases Table | Uniqueness is scoped to `(jurisdiction, citation_type, citation_normalized, decision_id)` to preserve conflicts and corrections without silent overwrites. |
| **Composite Grounding** | Tuple `(court, case_type, case_number, year)` | Grounding evidence that routes ambiguous or unassigned records to a quarantine queue. |
| **Air-Gap Quarantine** | Permitted Collector Boundary + Socket/DNS Test Safeguards | Network calls permitted exclusively in `dharanex.collectors`; pytest fixtures block socket connect and DNS calls during offline operations. |
| **Status Decomposition** | Independent Orthogonal Status Dimensions | Decouples byte integrity from source classification, digital signature verification, and relational judicial treatment. |
| **Judicial Treatment Modeling** | Evidence-Backed Relationships | `AFFIRMED`, `DISTINGUISHED`, `OVERRULED` are relational links between judgments, not lifecycle document states; authority defaults to `UNASSESSED`. |

## Stack Touched in Phase 1

- [ ] Project scaffold (`pyproject.toml`, `ruff`, `mypy`, `pytest`)
- [ ] Core Identity module (`dharanex.core.identity`, `dharanex.core.citation`)
- [ ] Filesystem Vault module (`dharanex.vault.manager`, `dharanex.vault.sidecar`, `dharanex.vault.audit`)
- [ ] SQLite persistence & migrations (`dharanex.storage.db`, `dharanex.storage.schema.sql`, `dharanex.storage.repositories`)
- [ ] Air-gap quarantine & automated socket/DNS verification test suite (`tests/fixtures/airgap.py`)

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
