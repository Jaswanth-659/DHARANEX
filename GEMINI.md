<!-- GSD:project-start source:PROJECT.md -->
## Project

**DHARANEX**

DHARANEX is an India-first, globally extensible, local-first legal intelligence platform designed to provide authoritative, temporally accurate, and verifiable legal research and document intelligence. Starting with a comprehensive legal data infrastructure covering all 28 Indian states, 8 Union Territories, the Supreme Court, High Courts, district courts, tribunals, and central/state legislation, it powers local, offline-capable AI reasoning while maintaining strict data provenance and air-gapped security.

**Core Value:** Authoritative, temporally accurate legal intelligence grounded strictly in verified statutory and judicial primary sources, operating entirely locally without external data leakage or ungrounded model hallucinations.

### Constraints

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
<!-- GSD:project-end -->

<!-- GSD:stack-start source:research/STACK.md -->
## Technology Stack

## Recommended Stack
### Core Technologies
| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| **Python** | 3.11.x | Core Runtime | Optimized bytecode execution, robust typing, mature legal NLP & data ecosystem, stable C-extension wheels on Windows 11. |
| **SQLite (with FTS5 & JSON1)** | 3.45+ (bundled with Python 3.11) | Canonical Relational Metadata & Typed Graph | Embedded zero-ops engine; ACID compliance; native FTS5 BM25 ranking; typed node/edge graph tables with indexed recursive CTEs (`WITH RECURSIVE`); zero RAM overhead when idle. |
| **Pydantic** | 2.6+ | Canonical Schemas & Document Validation | High-performance Rust-backed data validation; strict typing separating raw acquisition metadata, extracted text paragraphs, and verified graph relationships. |
| **pypdf / pdfplumber** | 4.0+ / 0.10+ | Digital Legal PDF Extraction | Pure-Python / pdfminer-backed parsing for born-digital judgments and statutory gazettes; extracts layout, bounding boxes, and metadata without heavyweight external dependencies. |
| **pytesseract / Tesseract OCR** | 5.3+ (Windows binary) | Local Fallback OCR for Scanned Legal PDFs | Standard offline OCR engine with traineddata models for English (`eng`) and Indian languages (`hin`, `tam`, `ben`, `mar`, etc.); low memory footprint on 16 GB RAM. |
| **llama-cpp-python** | 0.2.70+ | Local GGUF LLM Inference | CPU-first quantized inference (1.5B–3B GGUF models) using AVX2 instructions on Windows; optional cuBLAS/CUDA offload for MX450 benchmark evaluation; strictly capped RAM usage. |
### Supporting Libraries
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| **httpx** | 0.27+ | Controlled Online Acquisition Client | HTTP/2 support, strict timeout management, polite rate limiting, connection pooling, and SSL verification for official government portals. |
| **BeautifulSoup4 + lxml** | 4.12+ / 5.1+ | Legal HTML & Gazette Scraping / Parsing | High-speed, fault-tolerant parsing of India Code HTML structures, legislative tables, and judgment metadata. |
| **sentence-transformers / onnxruntime** | 2.6+ / 1.17+ | Local Semantic Embeddings | CPU-optimized inference for multilingual Indian legal text embeddings (e.g., `intfloat/multilingual-e5-small` or `BAAI/bge-small-en-v1.5`); ONNX Runtime ensures sub-100MB RAM usage. |
| **DuckDB** | 0.10+ | Analytical Queries & Bulk Parquet Processing | Embedded columnar engine for bulk export, Parquet analytics, and nationwide data aggregation; single-process writer mode. |
| **cryptography / hashlib** | Stdlib | Cryptographic Integrity & Provenance | SHA-256 document hashing, checksum verification, and immutable audit record generation. |
| **pytest + pytest-cov** | 8.0+ | Automated Pipeline Testing | Comprehensive unit and integration test coverage for all parsers, schemas, graph traversals, and offline guarantees. |
### Development Tools
| Tool | Purpose | Notes |
|------|---------|-------|
| **ruff** | Ultra-fast Python Linter & Formatter | Replaces flake8, isort, and black with instantaneous execution on Windows 11. |
| **mypy** | Strict Static Type Checking | Prevents schema drift and runtime type errors across complex legal models. |
## Installation
# Core metadata, parsing, and extraction
# Local embeddings & inference (CPU-first)
# Optional analytical engine & development tools
## Alternatives Considered
| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| **SQLite (Embedded)** | PostgreSQL + Apache AGE / Neo4j | Multi-user enterprise deployment with distributed write concurrency; unwarranted overhead for local-first single-developer architecture. |
| **SQLite FTS5 (BM25)** | Elasticsearch / Tantivy | Multi-terabyte distributed corpora; FTS5 provides sub-10ms BM25 queries across hundreds of thousands of legal sections and headnotes with zero background daemon overhead. |
| **llama.cpp (GGUF CPU-first)** | Ollama / vLLM / HuggingFace Transformers | vLLM requires high-end Linux GPUs; Ollama adds an external background service; `llama-cpp-python` runs embedded within the Python process with granular memory caps. |
| **pdfplumber + Tesseract** | PyMuPDF (AGPL) / Surya / Unstructured | PyMuPDF has strict AGPL licensing implications; pdfplumber + Tesseract maintains permissive Apache/MIT licensing and predictable memory behavior. |
## What NOT to Use
| Avoid | Why | Use Instead |
|-------|-----|-------------|
| **Kùzu Graph Database** | Official upstream GitHub repository has been archived; lack of maintenance creates critical technical debt. | SQLite typed node and edge tables with recursive CTEs (`WITH RECURSIVE`). |
| **Dedicated Vector Daemons (Milvus, Qdrant Server)** | High background memory usage (>1.5 GB idle), unnecessary microservices overhead on a 16 GB RAM Windows system. | Inverted index + SQLite FTS5 for Stage 1; embedded ONNX/LanceDB evaluated strictly under retrieval benchmarks in Stage 2. |
| **7B/13B Parameter LLMs as Default** | Will exhaust MX450 2GB VRAM immediately and induce severe Windows paging when running alongside system processes on 16 GB RAM. | Quantized 1.5B–3B GGUF models running CPU-first with AVX2 instruction acceleration. |
| **Third-Party Commercial Scraper APIs (as primary truth)** | Fragile, non-authoritative, lack legal provenance, violate data sovereignty. | Direct official primary source connectors with strict audit trails and cryptographic provenance. |
<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->
## Conventions

Conventions not yet established. Will populate as patterns emerge during development.
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->
## Architecture

Architecture not yet mapped. Follow existing patterns found in the codebase.
<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->
## Project Skills

No project skills found. Add skills to any of: `.claude/skills/`, `.agents/skills/`, `.cursor/skills/`, `.github/skills/`, or `.codex/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->
## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:
- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->



<!-- GSD:profile-start -->
## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` -- do not edit manually.
<!-- GSD:profile-end -->
