# Phase 2: National Source Registry & Extensible Adapter Framework - Research

**Researched:** 2026-11-25  
**Domain:** Indian Legal Primary Sources, Source Registry Modeling, Polite HTTPX Acquisition, Extensible Adapter Framework  
**Confidence:** HIGH (Official primary source structures verified via web research)

---

## 1. Verified Official Source Characteristics

### A. Central & State Legislation — India Code (`www.indiacode.nic.in`)
- **Platform Architecture:** DSpace digital repository software.
- **Verified URL Patterns:**
  - Item Metadata HTML Page: `https://www.indiacode.nic.in/handle/123456789/{handle_id}`
  - Raw Statutory PDF Bitstream: `https://www.indiacode.nic.in/bitstream/123456789/{handle_id}/{sequence}/{filename.pdf}`
- **Coverage:** Central Acts and state-linked legislative repositories hosted on India Code.
- **Access Constraints:** Standard HTTP/HTTPS GET requests to `/handle/` and `/bitstream/` without an official bulk JSON REST API. Polite rate limiting and explicit User-Agent are required to avoid IP blocks or 429/503 responses.

### B. Supreme Court of India — Consolidated SCR Portal (`scr.sci.gov.in` / `www.sci.gov.in`)
- **Platform Consolidation:** The earlier e-SCR and DigiSCR portals have been consolidated into the official **Supreme Court Reports (SCR) Portal** (`https://scr.sci.gov.in/`).
- **Coverage:** Reportable judgments with neutral citations (`INSC`), headnotes, and PDF judgment downloads.
- **Access Constraints:** Web portal interface; dynamic search forms or session/CAPTCHA controls on some endpoints (such as `judgments.ecourts.gov.in`) must be respected. Where an endpoint requires CAPTCHA or interactive browser verification, the collector MUST halt and record a `COVERAGE_GAP` (`CAPTCHA_GATED` or `INTERACTIVE_ONLY`) rather than bypassing any gate.

### C. High Courts, District Courts, Tribunals & State Gazettes
- India comprises the Union, **28 States**, **8 Union Territories**, **1 Supreme Court**, and **25 High Courts** (several with multiple benches, e.g., Bombay HC at Mumbai/Nagpur/Aurangabad/Goa; Allahabad HC at Prayagraj/Lucknow; Madras HC at Chennai/Madurai; Karnataka HC at Bengaluru/Dharwad/Kalaburagi; Madhya Pradesh HC at Jabalpur/Indore/Gwalior; Rajasthan HC at Jodhpur/Jaipur; Gauhati HC covering Assam/Nagaland/Mizoram/Arunachal Pradesh; Calcutta HC with Port Blair circuit bench).
- **Honest Coverage Principle:** In Phase 2, every jurisdiction and court/tribunal is seeded in the National Source Registry with its canonical metadata, jurisdiction code, source tier, and explicit `verification_status` (`UNVERIFIED` or `COVERAGE_GAP` until verified). No portal is claimed as live-accessible without verified acquisition.

---

## 2. Architecture Decisions for Phase 2

1. **Registry Persistence (`src/dharanex/registry/`):**
   - `seed_sources.json`: Declarative seed catalog covering the Union, all 28 States, all 8 UTs, SCI, all 25 High Courts + benches, major national tribunals (NCLAT, NCLT, NGT, ITAT, CESTAT, SAT, AFT, CAT), India Code, and state gazettes.
   - `legal_sources` and `coverage_gaps` SQLite tables added via schema migration in `dharanex.storage`.

2. **Extensible Adapter Framework (`src/dharanex/collectors/` & `src/dharanex/parsers/`):**
   - `BaseCollector` (abstract base class in `src/dharanex/collectors/base.py`): Jurisdiction-independent interface accepting a `CollectionRequest` and yielding `CollectedArtifact` items, plus an `AcquisitionPipeline` helper that persists collected bytes directly into Phase 1's `VaultManager`, `ContentObjectRepository`, `AcquisitionRepository`, and `DocumentSidecar`.
   - `BaseParser` (abstract base class in `src/dharanex/parsers/base.py`): Strictly offline interface operating on `bytes` / `ContentObject` from the vault; never imports networking libraries (`verify_import_boundaries` compliant).

3. **Polite HTTPX Client (`src/dharanex/collectors/http_client.py`):**
   - Strictly isolated inside `src/dharanex/collectors/`.
   - Per-host rate limiter tracking last request timestamp per domain (`min_interval_seconds = 1.5`).
   - Exponential backoff on `429`, `500`, `502`, `503`, `504`, and `httpx.TimeoutException` / `httpx.TransportError` (max 3 retries).
   - Strict SSL verification (`verify=True`), `timeout=30.0`, honest `User-Agent: DHARANEX-LegalResearch/0.1`.
   - Automatic detection of HTTP 403/429 or CAPTCHA markers in responses, raising a structured `SourceAccessRestrictedError` so callers record a `COVERAGE_GAP`.
