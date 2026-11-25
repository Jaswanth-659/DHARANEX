# Phase 2: National Source Registry & Extensible Adapter Framework - Context

**Gathered:** 2026-11-25  
**Status:** Ready for planning  

<domain>
## Phase Boundary

Phase 2 builds the nationwide legal source registry covering the Union, all 28 States, and 8 Union Territories with explicit coverage gap tracking, and implements the jurisdiction-independent Collector/Parser adapter framework, polite HTTPX acquisition client, and initial primary source connectors for Supreme Court of India (e-SCR) and Central Legislation (India Code).

Requirements covered:
- **REG-01**: Comprehensive registry cataloging legal information sources across the Union, all 28 Indian states, and 8 Union Territories.
- **REG-02**: Explicit coverage modeling across the Supreme Court of India, 25 High Courts with all benches, district/subordinate courts, tribunals, India Code, and state legislative gazettes.
- **REG-03**: Explicit `COVERAGE_GAP` classification for inaccessible, rate-limited, CAPTCHA-gated, or unverified sources rather than silent omission.
- **ADAPT-01**: Common, jurisdiction-independent `Collector` and `Parser` interfaces allowing new courts, tribunals, or state gazettes to be onboarded without modifying core pipeline logic.
- **ADAPT-02**: Polite HTTPX acquisition client with per-host rate-limiting, exponential backoff, and strict timeout handling.
- **ADAPT-03**: Initial primary source connectors for Supreme Court of India (e-SCR) and Central Legislation (India Code).

</domain>

<decisions>
## Implementation Decisions

### 1. National Source Registry Storage & Seeding (`REG-01`, `REG-02`, `REG-03`)
- **D2-01 (JSON Seed + SQLite Canonical Registry)**:
  - Seed registry maintained as a structured, version-controlled JSON seed file (`src/dharanex/registry/seed_sources.json`) and loaded idempotently into SQLite (`legal_sources` and `coverage_gaps` tables in `dharanex.db`).
  - Covers the Union, all 28 States, all 8 Union Territories, Supreme Court of India, all 25 High Courts with their principal seats and benches, major national tribunals, India Code, and state legislative gazettes.
- **D2-02 (Honest Coverage & Gap Classification)**:
  - Unprobed or restricted portals are explicitly marked `UNVERIFIED` or `COVERAGE_GAP` with structured `GapReason` codes (`CAPTCHA_GATED`, `AUTH_REQUIRED`, `RATE_LIMITED`, `PORTAL_UNSTABLE`, `NO_DIGITAL_ARCHIVE`, `UNPROBED_ENDPOINT`, `SCRAPE_PROHIBITED`), never claiming nationwide live access before verification.

### 2. Extensible Collector & Parser Framework (`ADAPT-01`, `ADAPT-02`)
- **D2-03 (Unified Pipeline Integration)**:
  - `BaseCollector` yields raw acquisition payloads and metadata directly into Phase 1's `VaultManager`, `ContentObjectRepository`, `AcquisitionRepository`, and `DocumentSidecar` pipeline.
  - `BaseParser` operates strictly offline on vault `ContentObject` bytes and never imports networking libraries.
- **D2-04 (Polite HTTPX Acquisition Client)**:
  - Strictly isolated inside `src/dharanex/collectors/` (verified by Phase 1's AST import boundary linter `verify_import_boundaries`).
  - Enforces polite defaults: `1.5s` per-host rate limit delay, max `3` retries with exponential backoff (for 429/5xx/timeouts), `30s` request timeout, strict SSL verification (`verify=True`), and an explicit, honest `DHARANEX-LegalResearch/0.1` User-Agent.

### 3. Initial Primary Source Connectors (`ADAPT-03`)
- **D2-05 (Dual Mode: Controlled Live Fetch + Offline Local-Import/Fixture Mode)**:
  - Both Supreme Court (e-SCR) and Central Legislation (India Code) connectors support:
    1. Controlled online fetch via the polite HTTPX client (when explicitly invoked by an operator).
    2. Offline local-file / fixture import mode (so automated tests and air-gapped workflows never touch the network).
  - Real portal constraints (e.g., e-Courts CAPTCHA gates, dynamic session tokens, or JavaScript-rendered views) are recorded explicitly in the registry and `COVERAGE_GAP` records rather than bypassed or fabricated.

</decisions>

<canonical_refs>
## Canonical References

- `.planning/PROJECT.md` — Constraints (solo developer, Windows 11, Python 3.11, 16 GB RAM), offline-first core value.
- `.planning/REQUIREMENTS.md` — `REG-01`, `REG-02`, `REG-03`, `ADAPT-01`, `ADAPT-02`, `ADAPT-03`.
- `.planning/ROADMAP.md` — Phase 2 scope and success criteria.
- `src/dharanex/core/airgap.py` — AST import boundary linter confining `httpx` strictly to `dharanex.collectors`.
- `src/dharanex/vault/manager.py` & `src/dharanex/storage/repositories.py` — Phase 1 Vault and SQLite WAL persistence.

</canonical_refs>
