# Requirements: DHARANEX

**Defined:** 2026-11-18  
**Core Value:** Authoritative, temporally accurate legal intelligence grounded strictly in verified statutory and judicial primary sources, operating entirely locally without external data leakage or ungrounded model hallucinations.

---

## v1 Requirements (Phase 1: National Legal Data Infrastructure & Knowledge Graph)

Requirements for initial release. Each maps to roadmap phases.

### Legal Entity Identity & Cryptographic Provenance

- [ ] **ID-01**: System assigns deterministic, stable canonical identifiers to all legal entities (courts, benches, judges, acts, sections, judgments, and legal parties) across all Indian jurisdictions.
- [ ] **ID-02**: System normalizes and links disparate Indian citation systems (Supreme Court neutral citations `INSC`, High Court neutral citations, e-Courts 16-character CNR numbers, and legacy law reporters like AIR/SCC/SCR).
- [ ] **PROV-01**: System computes and verifies SHA-256 cryptographic checksums for every acquired document at ingestion time to guarantee file integrity.
- [ ] **PROV-02**: System records immutable provenance records for every artifact, capturing original URL, acquisition timestamp, collector software version, collection method, and access condition/license metadata.
- [ ] **PROV-03**: System explicitly distinguishes file integrity (SHA-256) from official legal authenticity and precedential authority in all schemas and metadata.

### National Legal Source Registry & Extensible Adapters

- [ ] **REG-01**: System maintains a comprehensive registry cataloging legal information sources across the Union, all 28 Indian states, and 8 Union Territories.
- [ ] **REG-02**: Registry explicitly models coverage across the Supreme Court of India, 25 High Courts with all benches, district/subordinate courts, tribunals, India Code, and state legislative gazettes.
- [ ] **REG-03**: Registry records inaccessible, rate-limited, or blocked sources as explicit `COVERAGE_GAP` records rather than silent omissions.
- [ ] **ADAPT-01**: System defines a common, jurisdiction-independent `Collector` and `Parser` interface allowing new courts, tribunals, or state gazettes to be onboarded without modifying core pipeline logic.
- [ ] **ADAPT-02**: Acquisition client implements polite connection management, rate-limiting, exponential backoff, and strict timeout handling using HTTPX.
- [ ] **ADAPT-03**: System implements initial primary source connectors for the Supreme Court of India (e-SCR) and Central Legislation (India Code).

### Document Preservation & Local Raw Vault

- [ ] **VAULT-01**: System preserves all unaltered raw documents (PDF, HTML, XML) in a structured, content-addressed local filesystem vault organized by jurisdiction, document type, and SHA-256 hash.
- [ ] **VAULT-02**: System creates metadata sidecar files (`.meta.json`) alongside raw vault artifacts to preserve provenance independently of the relational database.
- [ ] **VAULT-03**: System provides an automated vault integrity audit tool that verifies all stored files against their recorded SHA-256 checksums to detect disk corruption or tampering.

### Canonical Schemas & Document Extraction

- [ ] **SCHEMA-01**: System defines canonical Pydantic models with strict separation between raw document metadata, extracted structured content, and verified legal relationships.
- [ ] **SCHEMA-02**: Document schemas support paragraph-level segmentation, preserving original paragraph numbers, headings, sub-clauses, and verbatim quotations.
- [ ] **PARSE-01**: System extracts text, coram (judge names), counsel, decision date, case numbers, and cited statutes from digital Supreme Court and High Court PDF judgments using `pdfplumber`.
- [ ] **PARSE-02**: System extracts acts, sections, sub-sections, legislative statements of objects, schedules, and amendment footnotes from India Code HTML and PDF sources.
- [ ] **OCR-01**: System provides an automated offline Tesseract OCR fallback for scanned legal PDFs, supporting English and Indian languages (starting with Hindi) when digital text streams are absent.

### Temporal Legislation & Amendment Engine

- [ ] **TEMP-01**: System models statutory provisions as point-in-time version trees with explicit validity ranges (`valid_from`, `valid_to`).
- [ ] **TEMP-02**: System tracks legislative events including date of presidential/gubernatorial assent, date of publication in official gazettes, and specific enforcement notification dates.
- [ ] **TEMP-03**: System models amendment transactions (insertions, substitutions, omissions, repeals, and saving clauses) linked to specific Amending Acts.
- [ ] **TEMP-04**: System supports point-in-time statutory resolution, allowing a user or pipeline to reconstruct the exact text of any section on any given historical date.

### Typed Legal Knowledge Graph & Citation Resolution

- [ ] **GRAPH-01**: System implements a typed node and edge knowledge graph directly in SQLite, modeling legal entities (`Court`, `Judge`, `Judgment`, `Act`, `Section`, `Amendment`, `Party`) and relationships (`DECIDED_BY`, `CITES`, `AMENDS`, `REPEALS`, `INTERPRETS`).
- [ ] **GRAPH-02**: Graph engine provides bounded recursive graph traversal via SQLite recursive Common Table Expressions (`WITH RECURSIVE`) to trace precedent trees and legislative amendment paths.
- [ ] **CITE-01**: System extracts statutory and judicial citations from judgment text and resolves them to canonical entities within the knowledge graph.
- [ ] **CITE-02**: Graph edges capture judicial treatment classifications (`CITES_NEUTRAL`, `AFFIRMED`, `DISTINGUISHED`, `DOUBTED`, `OVERRULED`) rather than assuming blanket favorable precedent.

### Offline Storage & Lexical Search

- [ ] **STORE-01**: System maintains an embedded SQLite database (`dharanex.db`) operating in Write-Ahead Logging (WAL) mode with zero external server dependencies.
- [ ] **STORE-02**: System defines clean repository interfaces isolating database operations, enabling future migration to external engines (e.g., PostgreSQL) without rewriting domain logic.
- [ ] **SEARCH-01**: System provides high-speed offline lexical full-text search with BM25 ranking across judgments, acts, and sections using SQLite FTS5.

### Air-Gap Quarantine & Testable Vertical Slice

- [ ] **AIR-01**: System enforces strict architectural quarantine: network access is prohibited outside the `collectors/` module, with automated socket tests verifying zero network activity during parsing, graph traversal, and search.
- [ ] **SLICE-01**: System demonstrates end-to-end acquisition/import, vault preservation, text extraction, validation, temporal resolution, and SQLite storage on a real Supreme Court judgment (e-SCR).
- [ ] **SLICE-02**: System demonstrates end-to-end acquisition/import, vault preservation, text extraction, validation, amendment versioning, and SQLite storage on a representative Central Act (India Code) with substantial amendment history.
- [ ] **BKUP-01**: System provides atomic SQLite + raw vault backup and restoration with cryptographic integrity verification.

### Interactive Knowledge Graph Explorer & Frontend

- [ ] **GRAPH-03**: System extends the typed SQLite knowledge graph with full entity/relationship coverage (`JURISDICTION`, `SUBSECTION`, `LEGAL_PRINCIPLE`, `LEGAL_ISSUE`, `PARAGRAPH`; `FOLLOWS`, `APPLIES`, `DISTINGUISHES`, `OVERRULES`, `REVERSES`, `AFFIRMS`, `SUPPORTS`, `CONTRADICTS`, `CONTAINS`, `RAISES`), separate 1:N `edge_evidence` records, decoupled judicial treatment, and bounded neighbourhood queries.
- [ ] **API-01**: System provides a local-only FastAPI backend bound strictly to `127.0.0.1` exposing entity search, bounded graph neighbourhood retrieval, node detail aggregation, edge evidence inspection, and provenance endpoints.
- [ ] **UI-01**: System provides a dark-themed interactive force-directed Legal Knowledge Graph visualization (`react-force-graph-2d` Canvas) with progressive expansion/collapse, node/edge styling by type & verification status, and interactive filters.
- [ ] **UI-02**: System provides a complete offline React/TypeScript frontend workspace (search bar, node inspector, edge evidence drawer, provenance inspection, and explicit loading/empty/error states) with zero runtime CDN or external network dependencies.
- [ ] **HIST-01**: System distinguishes the Main Legal Archive (all judgments/orders/legislation regardless of age, with zero file duplication) from the Historical / Old-Law Archive (repealed legislation and superseded statutory versions) via database relationships and filters.
- [ ] **HIST-02**: UI and API link judgments to the exact historical statutory version applied at the relevant date, display historical-law indicators and current-vs-historical version comparisons, and preserve independent precedential status.

### Automated National Legal & Regulatory Knowledge Repository (NLAE Expansion)

- [ ] **NLAE-01**: Unified repository taxonomy & binding-authority classification across all Indian legal & regulatory domains (courts, legislation, rules/notifications, circulars/guidance, and mandatory Traffic, Transport & Road Safety).
- [ ] **NLAE-02**: Jurisdiction-aware and time-aware traffic fine/penalty & state compounding schedule (`traffic_penalties`) distinguishing court-imposed penalties from state-notified compounding fees and never presenting expired fines as current.
- [ ] **NLAE-03**: Automated incremental acquisition pipeline with conditional ETag/SHA-256 change detection, retry/resume checkpointing, and zero overwriting of historical versions.
- [ ] **NLAE-04**: Human-in-the-loop CAPTCHA/auth pause-and-resume state machine (`PAUSED_HUMAN_REQUIRED`) that never bypasses access controls and resumes automatically after user verification.
- [ ] **NLAE-05**: Explicit `ApplicabilityStatus` tracking (`CURRENTLY_APPLICABLE`, `HISTORICAL_SUPERSEDED`, `REPEALED`, `AMENDED`, `NOT_YET_COMMENCED`, `SUPERSEDED_RULE_OR_NOTIFICATION`, `PENDING_OR_UNCERTAIN`).
- [ ] **NLAE-06**: Coverage & completeness measurement across jurisdiction × domain × document type × date range × language, strictly separating verified coverage from estimated or inaccessible (`COVERAGE_GAP`) coverage.

---

## v2 Requirements (Phase 2: Local AI Legal Intelligence)

Deferred to Phase 2. Tracked for architectural alignment.

- **LLM-01**: Local quantized LLM inference (1.5B–3B GGUF models) running CPU-first via `llama-cpp-python` within a 16 GB RAM budget.
- **HYBRID-01**: Hybrid retrieval combining SQLite FTS5 BM25 lexical ranking, local ONNX semantic embeddings, and graph traversal filters with Reciprocal Rank Fusion (RRF).
- **TREAT-01**: Automated judicial treatment extraction detecting overruling, distinguishing, and affirming language in precedent citations.
- **REASON-01**: Natural language question-answering with strict prompt-grounding in retrieved statutory sections and verified precedents (LLM is never the source of legal truth).

---

## v3 Requirements (Phase 3: Legal Document Intelligence & Drafting)

Deferred to Phase 3. Tracked for architectural alignment.

- **DOC-01**: Secure local upload and parsing of contracts, pleadings, and legal briefs.
- **CLAUSE-01**: Legal clause classification, liability detection, and missing protection identification.
- **DRAFT-01**: Grounded legal drafting assistance with explicit citations to supporting primary legal authorities.

---

## v4 Requirements (Phase 4: Case Intelligence & Evidence Analysis)

Deferred to Phase 4. Tracked for architectural alignment.

- **CASE-01**: Ingestion and entity extraction (parties, events, claims, evidence) for active litigation matters.
- **TIME-01**: Automated chronological case timeline construction with fact vs allegation distinction.
- **ISOL-01**: Cryptographically and physically isolated private case workspaces strictly partitioned from the public legal knowledge graph.

---

## Out of Scope

| Feature | Reason |
|---------|--------|
| **Mass Web Crawling in Phase 1** | Crawling all courts prior to validating pipeline integrity leads to corrupt data, IP blocks, and schema drift. |
| **Cloud AI APIs (OpenAI, Anthropic, etc.)** | Prohibited to guarantee complete data sovereignty, client confidentiality, and air-gapped offline operation. |
| **LLM as Source of Legal Truth** | Large language models hallucinate legal citations; all assertions must be grounded in deterministically retrieved primary sources. |
| **Kùzu Graph Database** | Excluded because upstream GitHub repository is archived. SQLite typed tables provide reliable embedded graph storage. |
| **Automated Replacement of Legal Counsel** | DHARANEX provides research and drafting intelligence; it does not issue binding legal advice or replace qualified advocates. |
| **Intermingling Case Evidence with Public Corpora** | Violates advocate-client privilege and confidentiality. |

---

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| ID-01 | Phase 1 | Pending |
| ID-02 | Phase 1 | Pending |
| PROV-01 | Phase 1 | Pending |
| PROV-02 | Phase 1 | Pending |
| PROV-03 | Phase 1 | Pending |
| VAULT-01 | Phase 1 | Pending |
| VAULT-02 | Phase 1 | Pending |
| VAULT-03 | Phase 1 | Pending |
| AIR-01 | Phase 1 | Pending |
| REG-01 | Phase 2 | Pending |
| REG-02 | Phase 2 | Pending |
| REG-03 | Phase 2 | Pending |
| ADAPT-01 | Phase 2 | Pending |
| ADAPT-02 | Phase 2 | Pending |
| ADAPT-03 | Phase 2 | Pending |
| SCHEMA-01 | Phase 3 | Pending |
| SCHEMA-02 | Phase 3 | Pending |
| PARSE-01 | Phase 3 | Pending |
| PARSE-02 | Phase 3 | Pending |
| OCR-01 | Phase 3 | Pending |
| TEMP-01 | Phase 4 | Pending |
| TEMP-02 | Phase 4 | Pending |
| TEMP-03 | Phase 4 | Pending |
| TEMP-04 | Phase 4 | Pending |
| GRAPH-01 | Phase 5 | Pending |
| GRAPH-02 | Phase 5 | Pending |
| CITE-01 | Phase 5 | Pending |
| CITE-02 | Phase 5 | Pending |
| STORE-01 | Phase 5 | Pending |
| STORE-02 | Phase 5 | Pending |
| SEARCH-01 | Phase 5 | Pending |
| SLICE-01 | Phase 6 | Pending |
| SLICE-02 | Phase 6 | Pending |
| BKUP-01 | Phase 6 | Pending |
| GRAPH-03 | Phase 7 | Pending |
| API-01 | Phase 7 | Pending |
| UI-01 | Phase 7 | Pending |
| UI-02 | Phase 7 | Pending |
| HIST-01 | Phase 7 | Pending |
| HIST-02 | Phase 7 | Pending |
| NLAE-01 | Phase 8 | Pending |
| NLAE-02 | Phase 8 | Pending |
| NLAE-03 | Phase 8 | Pending |
| NLAE-04 | Phase 8 | Pending |
| NLAE-05 | Phase 8 | Pending |
| NLAE-06 | Phase 8 | Pending |

**Coverage:**
- v1 requirements: 46 total
- Mapped to phases: 46
- Unmapped: 0 ✓

---
*Requirements defined: 2026-11-18*  
*Last updated: 2026-11-18 after project initialization*
