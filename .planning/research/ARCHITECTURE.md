# Architecture Research

**Domain:** Local-First Indian Legal Intelligence Infrastructure  
**Researched:** 2026-11-18  
**Confidence:** HIGH  

## Standard Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                    CONTROLLED ONLINE ACQUISITION LAYER (ONLINE ONLY)                    │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────┐  ┌──────────────────────┐  ┌───────────────────────────────┐  │
│  │ Supreme Court (eSCR) │  │  High Courts (25)    │  │ Central/State Acts (IndiaCode)│  │
│  │ Collector Adapter    │  │  Collector Adapters  │  │ Collector Adapters            │  │
│  └──────────┬───────────┘  └──────────┬───────────┘  └───────────────┬───────────────┘  │
│             │                         │                              │                  │
│             ▼                         ▼                              ▼                  │
│       ┌─────────────────────────────────────────────────────────────────────┐           │
│       │ Rate Limiter, Retry Manager & Checksum Verifier (HTTPX)             │           │
│       └──────────────────────────────────┬──────────────────────────────────┘           │
└──────────────────────────────────────────┼──────────────────────────────────────────────┘
                                           │
  ═════════════════════════════════════════╪════════════════════════════════════════════════
                     STRICT AIR-GAP / OFFLINE PROCESSING BOUNDARY
  ═════════════════════════════════════════╪════════════════════════════════════════════════
                                           ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                     LOCAL STORAGE & PRESERVATION LAYER (OFFLINE)                        │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────┐  ┌──────────────────────────────────────────┐  │
│  │  Immutable Raw Document Vault       │  │  SQLite Canonical Database (dharanex.db) │  │
│  │  (Local Filesystem: PDF / HTML)     │  │  - Document & Entity Metadata            │  │
│  │  - SHA-256 Content-Addressed Paths  │  │  - Provenance & Audit Logs               │  │
│  │  - Metadata Sidecars (.meta.json)   │  │  - Statutory Versions & Amendment Trees  │  │
│  └─────────────────────────────────────┘  │  - Typed Node & Edge Tables (Knowledge)  │  │
│                                           │  - FTS5 Full-Text Index (BM25 Search)    │  │
│                                           └──────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                     EXTRACTION, NORMALIZATION & GRAPH ENGINE                            │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────┐  ┌──────────────────────┐  ┌───────────────────────────────┐  │
│  │  PDF & OCR Parsers   │  │  Citation Normalizer │  │  Temporal Versioning Engine   │  │
│  │  (pdfplumber /       │  │  (INSC, HC, CNR,     │  │  (Assent, Gazette Dates,      │  │
│  │   Tesseract Fallback)│  │   Reporter Resolver) │  │   Insertion/Repeal Tracking)  │  │
│  └──────────┬───────────┘  └──────────┬───────────┘  └───────────────┬───────────────┘  │
│             │                         │                              │                  │
│             └─────────────────────────┼──────────────────────────────┘                  │
│                                       ▼                                                 │
│       ┌─────────────────────────────────────────────────────────────────────┐           │
│       │ Canonical Pydantic Document Models (Raw -> Extracted -> Verified)   │           │
│       └──────────────────────────────────┬──────────────────────────────────┘           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                     THREE-LAYER LEGAL INTELLIGENCE ENGINE                               │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐  │
│  │ Layer 1: Deterministic  │  │ Layer 2: Hybrid         │  │ Layer 3: Local LLM      │  │
│  │ - Graph Traversal (CTE) │  │ - FTS5 BM25 Lexical     │  │ - llama.cpp GGUF        │  │
│  │ - Statutory Timeline    │  │ - Local ONNX Embeddings │  │ - CPU-first (1.5B–3B)   │  │
│  │ - Treatment Analysis    │  │ - Combined Reciprocal   │  │ - Strictly Grounded in  │  │
│  │   (Overruled/Affirmed)  │  │   Rank Fusion (RRF)     │  │   Retrieved Primary Text│  │
│  └─────────────────────────┘  └─────────────────────────┘  └─────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### Component Responsibilities

| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| **Source Registry (`registry/`)** | Catalogs all national legal sources across 28 states, 8 UTs, courts, and gazettes. Tracks operational status, access restrictions, and coverage gaps. | Python data classes / Pydantic models with SQLite catalog table. |
| **Collector Framework (`collectors/`)** | Interface defining `fetch_document()`, `list_available()`, and `verify_provenance()`. Executes polite network requests. | `httpx` client with exponential backoff, rate limiting, and SHA-256 calculation. |
| **Document Vault (`vault/`)** | Local content-addressed file storage preserving unaltered raw documents. | Directory hierarchy: `vault/raw/{jurisdiction}/{year}/{sha256[:2]}/{sha256}.pdf`. |
| **Parser & Normalizer (`parsers/`)** | Extracts text, metadata, case titles, coram, and structured sections/paragraphs from raw documents. | `pdfplumber` for digital PDFs, `beautifulsoup4` for HTML, `tesseract` for image scans. |
| **Citation Resolver (`citation/`)** | Identifies and normalizes Indian legal citations (e.g., `2024 INSC 123`, `(2023) 4 SCC 100`, `2024:DHC:5678`, CNR numbers). | Regex patterns, heuristic entity parsers, and citation dictionary lookups. |
| **Temporal Engine (`temporal/`)** | Tracks chronological evolution of legislative provisions, amendments, and notification dates. | Directed acyclic graph (DAG) of statutory revisions stored in SQLite version tables. |
| **Storage Engine (`storage/`)** | Manages SQLite connection, FTS5 indexing, migrations, and repository abstractions. | Python SQLite wrapper with WAL mode (`PRAGMA journal_mode=WAL`), typed repositories. |
| **Intelligence Engine (`intelligence/`)** | Executes multi-layer retrieval (graph query, BM25, semantic embeddings) and orchestrates local LLM synthesis. | `llama-cpp-python` with quantized GGUF models running CPU-first. |

---

## Recommended Project Structure

```
dharanex/
├── src/
│   └── dharanex/
│       ├── __init__.py
│       ├── core/                    # Core primitives, configuration, exceptions
│       │   ├── config.py            # Environment, paths, hardware caps
│       │   ├── identity.py          # Stable legal entity & document IDs
│       │   └── provenance.py        # Cryptographic checksums & audit logging
│       ├── schemas/                 # Canonical Pydantic data models
│       │   ├── base.py              # Common document interfaces
│       │   ├── judgment.py          # Court judgment schemas (SCI, HC, District)
│       │   ├── legislation.py       # Statutory schemas (Act, Section, Amendment)
│       │   └── graph.py             # Typed Node and Edge definitions
│       ├── registry/                # National legal source registry
│       │   ├── models.py            # Source, jurisdiction, and status models
│       │   ├── registry.py          # Registry catalog & gap tracker
│       │   └── sources.json         # Seed registry of national & state sources
│       ├── collectors/              # Acquisition framework (Online only)
│       │   ├── base.py              # Base Collector / Adapter interface
│       │   ├── client.py            # HTTPX rate-limited, polite client
│       │   ├── sci.py               # Supreme Court / e-SCR adapter
│       │   └── indiacode.py         # India Code central legislation adapter
│       ├── vault/                   # Raw document preservation (Offline)
│       │   ├── vault.py             # Content-addressed filesystem manager
│       │   └── integrity.py         # SHA-256 verification & tamper audit
│       ├── parsers/                 # Offline document parsing & extraction
│       │   ├── base.py              # Base Parser interface
│       │   ├── pdf_parser.py        # pdfplumber digital PDF extractor
│       │   ├── html_parser.py       # India Code HTML parser
│       │   └── ocr_fallback.py      # Tesseract fallback OCR for scans
│       ├── storage/                 # Persistence layer (Offline)
│       │   ├── db.py                # SQLite connection & schema migrations
│       │   ├── schema.sql           # Tables: documents, nodes, edges, fts5
│       │   └── repositories/        # Repository pattern for entities & graph
│       ├── temporal/                # Statutory versioning & amendment tracking
│       │   ├── version_tree.py      # Point-in-time statutory resolver
│       │   └── amendment.py         # Amendment application & repeal modeling
│       └── intelligence/            # Three-layer reasoning engine (Offline)
│           ├── graph_traversal.py   # Recursive CTE graph query engine
│           ├── hybrid_retrieval.py  # BM25 (FTS5) + Local Embeddings (ONNX)
│           └── inference.py         # llama-cpp-python GGUF runner (CPU-first)
├── tests/                           # Automated test suite
│   ├── conftest.py                  # Pytest fixtures & mock documents
│   ├── unit/                        # Unit tests for schemas, IDs, checksums
│   ├── integration/                 # End-to-end pipeline & offline tests
│   └── fixtures/                    # Representative sample judgments & acts
├── data/                            # Local workspace data directories (gitignored)
│   ├── vault/                       # Content-addressed raw document store
│   └── dharanex.db                  # Canonical SQLite database
├── pyproject.toml                   # Project dependencies & build config
└── README.md
```
