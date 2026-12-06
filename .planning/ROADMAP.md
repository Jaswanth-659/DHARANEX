# Roadmap: DHARANEX

## Overview

DHARANEX is an India-first, globally extensible, local-first legal intelligence platform. Phase 1 constructs the nationwide legal data infrastructure and knowledge graph spanning all 28 Indian states, 8 Union Territories, the Supreme Court of India, 25 High Courts, district courts, tribunals, and central/state legislation. The execution roadmap follows a Vertical MVP progression: establishing core identity, cryptographic provenance, and air-gapped vault architecture first; expanding through nationwide source registry and extensible adapters; standardizing canonical document schemas and offline extraction; implementing temporal statutory versioning; constructing the embedded SQLite typed knowledge graph and FTS5 search; and culminating in an end-to-end verified vertical slice using real Supreme Court and Central Act primary sources.

## Phases

**Phase Numbering:**

- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

- [x] **Phase 1: Foundation, Provenance Vault & Identity Architecture** - Core legal entity IDs, SHA-256 content-addressed vault, immutable audit logs, and air-gap network boundary tests.
- [x] **Phase 2: National Source Registry & Extensible Adapter Framework** - Nationwide registry for 28 States, 8 UTs, Courts, and India Code, with coverage gap tracking and polite HTTPX collector framework.
- [x] **Phase 3: Canonical Document Modeling & Extraction Engine** - Pydantic models separating raw/extracted/verified data, paragraph-level segmentation, pdfplumber digital extraction, and offline Tesseract OCR fallback.
- [x] **Phase 4: Temporal Legislation & Amendment Engine** - Point-in-time statutory versioning trees, tracking assent/gazette dates, amendment operations (insertions/repeals), and temporal date reconstruction.
- [x] **Phase 5: Typed Knowledge Graph & Offline Lexical Search** - Embedded SQLite typed node/edge graph with recursive CTE traversals, citation resolution with judicial treatment classifications, and SQLite FTS5 BM25 search.
- [ ] **Phase 6: End-to-End Vertical Slice & Acceptance Verification** - Complete pipeline validation acquiring, preserving, extracting, versioning, indexing, backing up, and querying a real Supreme Court judgment and an amended Central Act with automated test suites.
- [ ] **Phase 7: Interactive Legal Knowledge Graph Explorer & Frontend** - Extended typed graph + 1:N `edge_evidence`, local-only `127.0.0.1` FastAPI backend, and offline React/TypeScript force-directed knowledge graph explorer.
- [ ] **Phase 8: Automated National Legal & Regulatory Knowledge Repository (NLAE)** - Unified multi-domain taxonomy, time/jurisdiction-aware traffic penalties, incremental acquisition with CAPTCHA-assisted resume, and coverage telemetry.

---

## Phase Details

### Phase 1: Foundation, Provenance Vault & Identity Architecture

**Goal:** Establish canonical entity identity standards, content-addressed cryptographic document preservation, audit logging, and air-gapped network isolation guarantees.
**Mode:** mvp
**Depends on:** Nothing (first phase)
**Requirements:** ID-01, ID-02, PROV-01, PROV-02, PROV-03, VAULT-01, VAULT-02, VAULT-03, AIR-01
**Success Criteria** (what must be TRUE):

  1. System generates deterministic, stable canonical identifiers for all legal entities, courts, benches, acts, sections, and judgments.
  2. Raw documents stored in the local vault are content-addressed by SHA-256 hash with accompanying `.meta.json` sidecar files containing acquisition metadata.
  3. Automated vault integrity audit successfully verifies all stored files against SHA-256 hashes and detects file tampering or bitrot.
  4. Schemas explicitly differentiate cryptographic file integrity from official legal authenticity and precedential authority.
  5. Automated air-gap socket tests prove zero unauthorized outbound network connections occur during offline operations.

**Plans**: 3 plans

Plans:
**Wave 1**

- [x] 01-01: Canonical legal identity, Indian citation normalization, and entity ID generators.

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 01-02: Content-addressed local filesystem vault, sidecar metadata, and SHA-256 integrity audit engine.

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 01-03: Provenance schemas, air-gap network quarantine enforcement, and automated socket verification tests.

### Phase 2: National Source Registry & Extensible Adapter Framework

**Goal:** Build the nationwide legal source registry covering the Union, all 28 States, and 8 UTs with coverage gap tracking, and implement the common Collector adapter framework.
**Mode:** mvp
**Depends on:** Phase 1
**Requirements:** REG-01, REG-02, REG-03, ADAPT-01, ADAPT-02, ADAPT-03
**Success Criteria** (what must be TRUE):

  1. Registry catalogs legal sources across the Union, all 28 States, and 8 UTs (Supreme Court, 25 High Courts with benches, district courts, tribunals, India Code, and state gazettes).
  2. Any inaccessible, rate-limited, or blocked legal source is explicitly classified and recorded as a `COVERAGE_GAP` record rather than silent omission.
  3. Extensible, jurisdiction-independent `Collector` and `Parser` interfaces allow adding new courts or gazettes without modifying core ingestion logic.
  4. Acquisition client executes polite HTTP/2 requests with configurable rate-limiting, exponential backoff, and strict timeout handling.
  5. Initial primary source adapters for Supreme Court (e-SCR) and Central Legislation (India Code) can successfully query and stage documents.

**Plans**: 3 plans

Plans:

- [x] 02-01: National Legal Source Registry data models, seed registry (28 states, 8 UTs, SCI, 25 HCs), and coverage gap tracking.
- [x] 02-02: Extensible Base Collector interface, polite HTTPX client with rate limiting and exponential backoff.
- [x] 02-03: Primary source connectors for Supreme Court (e-SCR) and Central Legislation (India Code).

### Phase 3: Canonical Document Modeling & Extraction Engine

**Goal:** Implement canonical Pydantic schemas, paragraph-level segmentation, digital PDF extraction, HTML/Act parsing, and offline Tesseract OCR fallback.
**Mode:** mvp
**Depends on:** Phase 2
**Requirements:** SCHEMA-01, SCHEMA-02, PARSE-01, PARSE-02, OCR-01
**Success Criteria** (what must be TRUE):

  1. Canonical schemas strictly separate raw document metadata, extracted structured content, and verified legal relationships.
  2. Document extractor segments legal texts at the paragraph level, preserving paragraph numbering, headings, and verbatim quotations.
  3. Digital PDF parser extracts coram, case numbers, counsel, dates, and text from Supreme Court and High Court judgments using `pdfplumber`.
  4. Legislative parser extracts acts, sections, sub-sections, schedules, and amendment footnotes from India Code HTML and PDF sources.
  5. Automated offline Tesseract OCR fallback extracts text from scanned or non-searchable legal PDFs with Indian language support.

**Plans**: 3 plans

Plans:

- [x] 03-01: Canonical Pydantic schemas for judgments, statutes, and paragraph-level segmentation models.
- [x] 03-02: Digital PDF judgment extractor (`pdfplumber`) and India Code HTML/XML legislative parser.
- [x] 03-03: Offline Tesseract OCR fallback engine with image pre-processing and language model routing.

### Phase 4: Temporal Legislation & Amendment Engine

**Goal:** Implement point-in-time statutory versioning trees, tracking assent dates, official gazette notifications, amendment operations (insertions/repeals), and temporal date reconstruction.
**Mode:** mvp
**Depends on:** Phase 3
**Requirements:** TEMP-01, TEMP-02, TEMP-03, TEMP-04
**Success Criteria** (what must be TRUE):

  1. System models statutory provisions as version trees with explicit temporal validity date ranges (`valid_from`, `valid_to`).
  2. System records legislative milestones: presidential/gubernatorial assent date, official gazette publication date, and specific section enforcement dates.
  3. System models discrete amendment operations (insertions, substitutions, omissions, repeals, saving clauses) linked to Amending Acts.
  4. Point-in-time resolver reconstructs the exact statutory text of any section as it stood on any arbitrary historical date.

**Plans**: 2 plans

Plans:

- [x] 04-01: Temporal statutory data models, legislative event tracking, and amendment operation primitives.
- [x] 04-02: Point-in-time statutory resolution engine and temporal text reconstruction with validation tests.

### Phase 5: Typed Knowledge Graph & Offline Lexical Search

**Goal:** Implement embedded SQLite typed node/edge graph with recursive CTE traversals, citation resolution with judicial treatment classifications, and SQLite FTS5 BM25 search.
**Mode:** mvp
**Depends on:** Phase 4
**Requirements:** GRAPH-01, GRAPH-02, CITE-01, CITE-02, STORE-01, STORE-02, SEARCH-01
**Success Criteria** (what must be TRUE):

  1. Embedded SQLite database (`dharanex.db`) operates in WAL mode with zero background daemon overhead.
  2. Typed node and edge tables represent courts, judges, judgments, acts, sections, and amendment operations.
  3. Bounded recursive CTE queries (`WITH RECURSIVE`) trace citation networks, precedent trees, and statutory amendment lineages in sub-10ms queries.
  4. Citation resolver extracts statutory/case citations from judgment text and assigns judicial treatment types (`AFFIRMED`, `DISTINGUISHED`, `OVERRULED`).
  5. SQLite FTS5 index provides instantaneous offline full-text search with BM25 relevance ranking across judgments and statutes.

**Plans**: 3 plans

Plans:

- [x] 05-01: SQLite WAL storage engine, migrations, and repository pattern interfaces.
- [x] 05-02: Typed knowledge graph schema and bounded recursive CTE query engine.
- [x] 05-03: Citation extractor with judicial treatment modeling and SQLite FTS5 BM25 full-text search.

### Phase 6: End-to-End Vertical Slice & Acceptance Verification

**Goal:** Validate the complete pipeline by acquiring, preserving, extracting, versioning, indexing, and querying a real Supreme Court judgment and an amended Central Act with automated test suites.
**Mode:** mvp
**Depends on:** Phase 5
**Requirements:** SLICE-01, SLICE-02, BKUP-01
**Success Criteria** (what must be TRUE):

  1. End-to-end pipeline demonstrates acquisition/import, vault preservation, text extraction, validation, and SQLite indexing of a real Supreme Court judgment (e-SCR).
  2. End-to-end pipeline demonstrates acquisition/import, vault preservation, text extraction, validation, amendment versioning, and SQLite indexing of a representative Central Act (India Code) with amendment history.
  3. User can execute an offline search finding the judgment and act, traverse the knowledge graph to citations, reconstruct statutory text on historical dates, and perform verified SQLite + vault backup & restore.
  4. Automated test suite runs entirely offline on Windows 11 with 100% pass rate and measurable acceptance criteria.

**Plans**: 2 plans

Plans:

- [ ] 06-01: Vault + SQLite backup/restore (`BKUP-01`) and Supreme Court judgment (SCR) vertical slice ingestion, preservation, extraction, and graph validation (`SLICE-01`).
- [ ] 06-02: Central Act (India Code) vertical slice ingestion, amendment version tree reconstruction, FTS5 search, and end-to-end acceptance test suite (`SLICE-02`).

### Phase 7: Interactive Legal Knowledge Graph Explorer & Frontend

**Goal:** Deliver an interactive, evidence-backed, force-directed Legal Knowledge Graph explorer and local-only React/TypeScript frontend powered by a `127.0.0.1`-bound FastAPI API over canonical SQLite storage.
**Mode:** mvp
**Depends on:** Phase 6
**Requirements:** GRAPH-03, API-01, UI-01, UI-02, HIST-01, HIST-02
**Success Criteria** (what must be TRUE):

  1. Graph schema supports all required legal entity & relationship types with a separate 1:N `edge_evidence` table, decoupled judicial treatment, and explicit verification statuses (`VERIFIED`, `UNVERIFIED_AI`, `AMBIGUOUS`, `AWAITING_REVIEW`).
  2. Local-only FastAPI server bound strictly to `127.0.0.1` provides bounded neighbourhood queries, entity search, node detail aggregation, edge evidence inspection, and provenance endpoints.
  3. Interactive dark-themed React + TypeScript + `react-force-graph-2d` workspace supports progressive expansion/collapse, filtering, search/highlight, node/edge inspection, and explicit sparse/empty/error states with zero fabricated data.
  4. Built frontend runs 100% offline with zero external CDN or runtime internet requests, backed by backend, API, frontend, integration, and offline acceptance tests.

**Plans**: 3 plans

Plans:

- [ ] 07-01: Extended graph schema (`NodeType`/`EdgeType`), 1:N `edge_evidence` table, and bounded filtered neighbourhood queries (`GRAPH-03`).
- [ ] 07-02: Local-only `127.0.0.1` FastAPI backend, Pydantic response models, and API integration tests (`API-01`).
- [ ] 07-03: React 18 + TypeScript + `react-force-graph-2d` frontend explorer, offline Vite build, and frontend/E2E tests (`UI-01`, `UI-02`).

### Phase 8: Automated National Legal & Regulatory Knowledge Repository (NLAE)

**Goal:** Expand NLAE into a unified, continuously maintainable Indian Legal & Regulatory Knowledge Repository covering all legal domains, mandatory Traffic/Transport/Road Safety schedules, automated incremental acquisition with CAPTCHA-assisted resume, and verified coverage telemetry (see [NLAE-ARCHITECTURE-SPEC.md](file:///e:/2030_PROJECTS/DHARANEX/.planning/NLAE-ARCHITECTURE-SPEC.md)).
**Mode:** mvp
**Depends on:** Phase 7
**Requirements:** NLAE-01, NLAE-02, NLAE-03, NLAE-04, NLAE-05, NLAE-06
**Plans**: 3 plans

Plans:

- [ ] 08-01: Unified domain taxonomy, binding-authority & applicability enums, and time/jurisdiction-aware `traffic_penalties` schema (`NLAE-01`, `NLAE-02`, `NLAE-05`).
- [ ] 08-02: Automated incremental job runner, checkpointing, and CAPTCHA-assisted pause/resume state machine (`NLAE-03`, `NLAE-04`).
- [ ] 08-03: Coverage & completeness telemetry and jurisdiction/transport/regulatory adapters (`NLAE-06`).

---

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation, Provenance Vault & Identity Architecture | 3/3 | Complete | 2026-11-25 |
| 2. National Source Registry & Extensible Adapter Framework | 3/3 | Complete | 2026-12-02 |
| 3. Canonical Document Modeling & Extraction Engine | 3/3 | Complete | 2026-12-05 |
| 4. Temporal Legislation & Amendment Engine | 2/2 | Complete | 2026-12-05 |
| 5. Typed Knowledge Graph & Offline Lexical Search | 3/3 | Complete | 2026-12-06 |
| 6. End-to-End Vertical Slice & Acceptance Verification | 0/2 | Ready to execute | - |
| 7. Interactive Legal Knowledge Graph Explorer & Frontend | 0/3 | Planned | - |
| 8. Automated National Legal & Regulatory Knowledge Repository (NLAE) | 0/3 | Planned | - |
