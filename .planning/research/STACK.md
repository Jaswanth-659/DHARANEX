# Stack Research

**Domain:** Local-First Indian Legal Intelligence Infrastructure  
**Researched:** 2026-11-18  
**Confidence:** HIGH  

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

---

## Installation

```bash
# Core metadata, parsing, and extraction
pip install pydantic>=2.6.0 pypdf>=4.0.0 pdfplumber>=0.10.0 beautifulsoup4>=4.12.0 lxml>=5.1.0 httpx>=0.27.0

# Local embeddings & inference (CPU-first)
pip install onnxruntime>=1.17.0 sentence-transformers>=2.6.0 llama-cpp-python>=0.2.70

# Optional analytical engine & development tools
pip install duckdb>=0.10.0 pytest>=8.0.0 pytest-cov>=5.0.0 ruff>=0.3.0 mypy>=1.9.0
```

---

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| **SQLite (Embedded)** | PostgreSQL + Apache AGE / Neo4j | Multi-user enterprise deployment with distributed write concurrency; unwarranted overhead for local-first single-developer architecture. |
| **SQLite FTS5 (BM25)** | Elasticsearch / Tantivy | Multi-terabyte distributed corpora; FTS5 provides sub-10ms BM25 queries across hundreds of thousands of legal sections and headnotes with zero background daemon overhead. |
| **llama.cpp (GGUF CPU-first)** | Ollama / vLLM / HuggingFace Transformers | vLLM requires high-end Linux GPUs; Ollama adds an external background service; `llama-cpp-python` runs embedded within the Python process with granular memory caps. |
| **pdfplumber + Tesseract** | PyMuPDF (AGPL) / Surya / Unstructured | PyMuPDF has strict AGPL licensing implications; pdfplumber + Tesseract maintains permissive Apache/MIT licensing and predictable memory behavior. |

---

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| **Kùzu Graph Database** | Official upstream GitHub repository has been archived; lack of maintenance creates critical technical debt. | SQLite typed node and edge tables with recursive CTEs (`WITH RECURSIVE`). |
| **Dedicated Vector Daemons (Milvus, Qdrant Server)** | High background memory usage (>1.5 GB idle), unnecessary microservices overhead on a 16 GB RAM Windows system. | Inverted index + SQLite FTS5 for Stage 1; embedded ONNX/LanceDB evaluated strictly under retrieval benchmarks in Stage 2. |
| **7B/13B Parameter LLMs as Default** | Will exhaust MX450 2GB VRAM immediately and induce severe Windows paging when running alongside system processes on 16 GB RAM. | Quantized 1.5B–3B GGUF models running CPU-first with AVX2 instruction acceleration. |
| **Third-Party Commercial Scraper APIs (as primary truth)** | Fragile, non-authoritative, lack legal provenance, violate data sovereignty. | Direct official primary source connectors with strict audit trails and cryptographic provenance. |
