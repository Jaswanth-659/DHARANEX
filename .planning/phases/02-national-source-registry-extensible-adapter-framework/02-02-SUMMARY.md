---
phase: 02-national-source-registry-extensible-adapter-framework
plan: 02
subsystem: adapters
tags: [httpx, rate-limiting, collectors, parsers, airgap]
requirements-completed:
  - ADAPT-01
  - ADAPT-02
completed: 2026-12-02
---

# Plan 02-02 Summary: Extensible Adapter Framework & Polite HTTPX Client

**Implemented `BaseCollector`, offline-only `BaseParser`, `PoliteHttpClient` (isolated in `dharanex.collectors`), and `AcquisitionPipeline` bridging to Phase 1's vault and SQLite authority.**

- Implemented `PoliteHttpClient` (`src/dharanex/collectors/http_client.py`) with 1.5s per-host rate limiting, exponential backoff retries (max 3), 30s timeout, strict SSL, and CAPTCHA/403 detection raising `SourceAccessRestrictedError`.
- Implemented `BaseCollector` (`src/dharanex/collectors/base.py`), `BaseParser` (`src/dharanex/parsers/base.py`), and `AcquisitionPipeline` (`src/dharanex/collectors/pipeline.py`).
- Verified by `tests/unit/test_http_client.py` (5/5 passing) and `tests/unit/test_adapter_framework.py` (3/3 passing), plus AST import boundary checks.
