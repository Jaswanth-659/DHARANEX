# DHARANEX

## What This Is

DHARANEX is an India-first, globally extensible, local-first legal intelligence platform designed to provide authoritative, temporally accurate, and verifiable legal research and document intelligence. Starting with a comprehensive legal data infrastructure covering all 28 Indian states, 8 Union Territories, the Supreme Court, High Courts, district courts, tribunals, and central/state legislation, it powers local, offline-capable AI reasoning while maintaining strict data provenance and air-gapped security.

## Core Value

Authoritative, temporally accurate legal intelligence grounded strictly in verified statutory and judicial primary sources, operating entirely locally without external data leakage or ungrounded model hallucinations.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] **Jurisdiction-Independent Document Identity System**: Canonical, stable legal entity and document identifiers harmonizing Supreme Court neutral citations, High Court neutral citations, legacy law reporters (AIR/SCC/SCR), and e-Courts CNR numbers.
- [ ] **Cryptographic Provenance & Vault Architecture**: Structured local filesystem vault preserving raw legal documents (PDF/HTML/XML) with SHA-256 integrity verification, acquisition timestamps, source URLs, collection methods, and immutable audit logs.
- [ ] **Temporal Legislation & Amendment Engine**: Point-in-time statutory versioning tracking insertions, substitutions, repeals, presidential/gubernatorial assent dates, gazette notification dates, and retrospective effects.
- [ ] **Main Legal Archive & Historical / Old-Law Archive**: Maintain all acquired judgments and current/historical materials in the Main Legal Archive without duplicating files, while surfacing repealed/superseded statutory versions in a Historical / Old-Law Archive view linked to the exact statutory versions applied by judgments (preserving independent precedential status).
- [ ] **Canonical Metadata & Paragraph-Level Schemas**: Structured schemas separating raw document artifacts, extracted canonical text/paragraphs, and verified legal relationships/citations.
- [ ] **National Legal Source Registry & Extensible Adapter Architecture**: Jurisdiction-independent Collector and Parser plugin interfaces for Supreme Court, 25 High Courts & benches, district/subordinate courts, tribunals, India Code, state legislatures, and official gazettes.
- [ ] **Offline-First Storage Engine**: Embedded SQLite database for relational metadata, source provenance, audit records, citations, statutory versions, and typed node/edge knowledge graph with bounded recursive traversal.
- [ ] **Full-Text Lexical Search**: High-speed offline lexical retrieval and BM25 ranking via SQLite FTS5.
- [ ] **Three-Layer Intelligence Architecture**:
  1. *Deterministic/Symbolic Engine*: Knowledge graph traversal, citation resolution, statutory timeline tracking, court hierarchy rules, and precedent treatment analysis.
  2. *Hybrid Retrieval*: Combined BM25 lexical ranking, local semantic embeddings (multilingual Indian legal models such as multilingual E5), and graph-based retrieval.
  3. *Local LLM Inference*: Quantized GGUF models (1.5B–3B parameter class) executed via llama.cpp CPU-first, with outputs strictly grounded in retrieved primary authorities.
- [ ] **Controlled Acquisition & Strict Air-Gap**: Controlled online access permitted exclusively for data acquisition and updates; 100% of document extraction, OCR, embedding, graph construction, retrieval, and inference runs offline.
- [ ] **Vertical Slice Prototype (Milestone 1)**: End-to-end import, preservation, parsing, validation, and auditable storage of a real Supreme Court judgment and a representative Central Act with amendment history, backed by automated tests and measurable acceptance criteria.
- [ ] **Legal Document Intelligence & Drafting (Phase 3 Foundation)**: Clause classification, risk/liability detection, missing protection identification, and grounded drafting recommendations.
- [ ] **Case Intelligence & Evidence Analysis (Phase 4 Foundation)**: Fact/party/claim extraction, chronological timelines, inconsistency detection, and private case workspace isolation.

### Out of Scope

- **Unrestricted Web Scraping & Bulk Crawlers in Phase 1**: Massive unverified crawling deferred until the foundational pipeline, adapters, schemas, and rate-limiting controls are verified.
- **Cloud-Based AI APIs / Remote LLM Inference**: Prohibited to guarantee data sovereignty, privacy, and true local-first air-gapped operation.
- **LLM as Source of Legal Truth**: Generative models will never invent legal facts or cite non-retrieved statutes; all legal assertions require deterministic source grounding.
- **Kùzu Graph Database**: Excluded because upstream repository has been archived; typed node/edge graph modeled directly in SQLite.
- **Dedicated Vector Database Infrastructure (LanceDB/Milvus/Qdrant) in Phase 1**: Deferred until retrieval volume and benchmarks justify additional engine complexity.
- **Automated Replacement for Professional Legal Advice**: System provides intelligence, discovery, and drafting assistance; never issues guaranteed legal protection or substitutes for qualified legal counsel.
- **Intermingling Private Case Data with Public Knowledge Graph**: Strict architectural boundary isolating user evidence from public legal corpora.

## Context

DHARANEX addresses the acute fragmentation and complexity of Indian law across 28 States and 8 UTs. Indian legal data is distributed across diverse portals (e-SCR, India Code, High Court websites, eCourts Services, state gazettes, tribunal archives) with inconsistent metadata, non-standard citations, and frequent statutory amendments.

The long-term platform comprises four interconnected phases:
1. **Phase 1**: National Legal Data Infrastructure & Knowledge Graph
2. **Phase 2**: Local AI Legal Intelligence & Hybrid Retrieval
3. **Phase 3**: Legal Document Intelligence, Clause Analysis & Drafting
4. **Phase 4**: Case Intelligence, Evidence Chronologies & Contradiction Detection

All four phases build upon a single shared, modular architecture maintained by a solo developer.

## Constraints

- **Developer Profile**: Solo developer — architecture must emphasize simplicity, zero-ops maintenance, modular interfaces, and high testability.
- **Operating System**: Windows 11.
- **Runtime**: Python 3.11.
- **Memory & Compute**: 16 GB system RAM; NVIDIA GeForce MX450 with 2 GB VRAM.
  - Ingestion, graph processing, and embedding models must strictly run within available RAM.
  - Local LLM inference must prioritize quantized 1.5B–3B GGUF models on CPU via llama.cpp; 7B models cannot be assumed stable without extensive benchmarking.
  - MX450 GPU offload evaluated strictly via benchmarks.
- **Network & Privacy**: Internet access is permitted *exclusively* for controlled data acquisition and updates. All document parsing, normalization, embedding, graph construction, search, and AI inference must function 100% offline.
- **Legal Accuracy & Provenance**: Every entity, citation, and statutory version must maintain auditable provenance. Cryptographic checksums verify integrity, but legal authority and precedential status require domain validation.
- **Database Architecture**: Embedded-first. SQLite for relational metadata, FTS5 search, and typed graph tables. Local filesystem for the raw document vault. Optional DuckDB for bulk analytics and Parquet datasets.

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Embedded-First Multi-Engine (SQLite + FTS5 + Local Vault) | Avoids heavyweight external database servers (Postgres, Neo4j) during initial phases; zero-ops on Windows 11 with 16 GB RAM. | — Pending |
| Three-Layer Legal Intelligence | Generative LLMs hallucinate; grounding legal answers in deterministic graphs and hybrid retrieval ensures high legal fidelity. | — Pending |
| CPU-First Quantized Small Models (1.5B–3B GGUF) | MX450 has only 2 GB VRAM; CPU execution with llama.cpp preserves stability and avoids out-of-memory crashes on 16 GB RAM. | — Pending |
| Extensible Adapter Architecture | Allows progressive coverage of 28 States, 8 UTs, 25 High Courts, and tribunals without modifying core ingestion logic. | — Pending |
| Exclude Archived Kùzu Dependency | Kùzu repository is archived; SQLite typed node/edge tables provide reliable, zero-dependency embedded graph storage. | — Pending |
| Milestone 1 Foundational Vertical Slice | Proves end-to-end pipeline (identity, provenance, temporal tracking, schemas, SQLite storage, tests) on real SCI + Central Act documents before scaling. | — Pending |
| Strict Air-Gap Isolation for Processing | Enforces local privacy for user documents and prevents telemetry or unauthorized outbound requests. | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-11-18 after initialization*
