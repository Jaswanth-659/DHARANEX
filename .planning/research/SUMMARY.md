# Research Summary: DHARANEX Legal Intelligence Platform

**Domain:** Local-First Indian Legal Intelligence Infrastructure  
**Researched:** 2026-11-18  
**Confidence:** HIGH  

---

## Executive Summary

DHARANEX requires a highly disciplined, multi-layered architecture to fulfill its mission of delivering authoritative, temporally accurate, nationwide Indian legal intelligence on standard local hardware (Windows 11, 16 GB RAM, 2 GB VRAM MX450, solo developer).

Indian legal data spans 28 States, 8 Union Territories, the Supreme Court, 25 High Courts, hundreds of district courts, and tribunals. This data is structurally fragmented across varying official portals (e-SCR, India Code, e-Courts Services, State Gazettes) and characterized by frequent legislative amendments, distinct citation formats, and varying digital accessibility.

The research establishes:
1. **Air-Gap Integrity**: Controlled online access is strictly quarantined to the acquisition layer. All subsequent document processing, extraction, normalization, knowledge graph construction, embedding generation, search, and AI inference must run 100% offline.
2. **Three-Layer Intelligence**: Generative LLMs must **never** be treated as sources of legal truth. Legal answers must be deterministically grounded in knowledge graph traversals, statutory version trees, and hybrid BM25/semantic retrieval before local LLMs (1.5B–3B GGUF running CPU-first) synthesize explanations.
3. **Embedded Zero-Ops Persistence**: SQLite serves as the canonical relational and graph store (with indexed recursive CTEs for graph traversal and FTS5 for sub-10ms BM25 full-text search), coupled with a local filesystem vault for SHA-256 content-addressed raw document preservation. Dedicated external database servers and archived dependencies (such as Kùzu) are avoided.
4. **Separation of Concerns**: Cryptographic integrity (SHA-256) is distinguished from official legal authenticity, and citations are distinguished from approved precedents through explicit judicial treatment classification. Inaccessible sources are explicitly recorded as coverage gaps.

---

## Key Stack Decisions

| Layer | Recommended Choice | Rationale |
|-------|-------------------|-----------|
| **Core Runtime** | Python 3.11 (Windows 11) | High-performance typing, stable C-extension wheels, rich legal processing ecosystem. |
| **Relational & Graph Database** | SQLite (WAL mode, JSON1) | Embedded, zero-ops, ACID-compliant, native recursive graph queries, zero idle RAM usage. |
| **Lexical Retrieval Engine** | SQLite FTS5 (BM25) | Native full-text index with sub-10ms search across hundreds of thousands of sections and paragraphs. |
| **Data Validation & Schemas** | Pydantic 2.6+ | Strict separation of raw document metadata, extracted text/paragraphs, and verified graph relationships. |
| **Document Vault** | Filesystem Content-Addressed Store | SHA-256 hashed directory structure preserving unaltered PDF/HTML primary sources. |
| **PDF Extraction & OCR** | `pdfplumber` + `pytesseract` | Permissive licensing (MIT/Apache), robust layout extraction, and reliable offline Indian language OCR fallback. |
| **Controlled Acquisition** | `httpx` (HTTP/2, rate-limited) | Polite connection management, SSL validation, and clear error categorization. |
| **Local Embeddings** | `onnxruntime` + Multilingual E5/BGE-small | CPU-optimized semantic search with sub-150MB memory footprint. |
| **Local LLM Inference** | `llama-cpp-python` (GGUF, CPU-first) | High-speed 4-bit quantized execution (1.5B–3B models) via AVX2 instructions; strictly respects 16 GB system memory budget. |

---

## Critical Pitfalls & Mitigations

1. **Integrity vs Authenticity vs Precedent:** Maintain distinct fields for byte integrity, source provenance tier (`OFFICIAL_PRIMARY`), official publication status, and judicial treatment (`OVERRULED`, `AFFIRMED`, `DISTINGUISHED`).
2. **Temporal Statutory Blindness:** Model legislative provisions as temporal version trees with effective date ranges (`valid_from`, `valid_to`), assent dates, gazette notification dates, and discrete amendment transactions.
3. **Nationwide Coverage Assumption:** Do not assume India Code covers state laws. Explicitly register all 28 States and 8 UTs in the National Source Registry and record missing state feeds as `COVERAGE_GAP`.
4. **Hardware & VRAM Exhaustion:** MX450 has only 2 GB VRAM. Enforce CPU-first inference with small quantized models (1.5B–3B) and stream database cursors to prevent Windows paging.
5. **Silent Acquisition Failure:** Classify and record all network errors, CAPTCHAs, and HTTP blocks as structured coverage gaps rather than silently dropping data or returning empty results.
6. **Network Leakage:** Strictly quarantine network imports to `collectors/`. Enforce offline environment variables (`HF_HUB_OFFLINE=1`, `DO_NOT_TRACK=1`) and verify via automated socket interception tests.

---

## Implications for Phase 1 & Milestone 1

- **Do Not Build Mass Crawlers First:** Phase 1 must establish the foundation—identity standards, cryptographic provenance, canonical schemas, temporal versioning, SQLite storage, and the National Source Registry.
- **Vertical Slice Validation:** Milestone 1 must test this complete pipeline against representative real documents:
  - A real Supreme Court judgment (e-SCR PDF with neutral citation `INSC`).
  - A representative Central Act with substantial amendment history (e.g., Arbitration and Conciliation Act, 1996 or Consumer Protection Act, 2019 from India Code).
- **Automated Acceptance Criteria:** All components must be accompanied by automated unit and integration tests verifying offline operation, schema validation, citation resolution, and graph traversal before scaling to nationwide acquisition.
