# Phase 1: Foundation, Provenance Vault & Identity Architecture - Context

**Gathered:** 2026-11-19  
**Status:** Ready for planning  

<domain>
## Phase Boundary

Phase 1 establishes the production-quality core data architecture, stable legal identity system, content-addressed cryptographic raw document vault, immutable provenance tracking, and air-gapped network boundary enforcement with automated tests. This is a foundational vertical slice that underpins all downstream legal intelligence, statutory parsing, and knowledge graph construction.

Requirements covered:
- **ID-01**: Deterministic, stable canonical identifiers for legal entities across Indian jurisdictions.
- **ID-02**: Normalization and linking of disparate Indian citation systems (Neutral Citation, CNR, AIR, SCC, SCR).
- **PROV-01**: SHA-256 cryptographic checksum computation and verification for raw document integrity.
- **PROV-02**: Immutable provenance records (source URL, acquisition timestamp, collector version, licensing metadata).
- **PROV-03**: Explicit distinction between file integrity, official legal authenticity, and precedential authority.
- **VAULT-01**: Content-addressed local filesystem vault organized by jurisdiction, document type, year, and SHA-256 prefix.
- **VAULT-02**: Metadata sidecar files (`.meta.json`) stored alongside raw artifacts.
- **VAULT-03**: Automated vault integrity audit engine verifying files against hashes to detect corruption or tampering.
- **AIR-01**: Strict architectural quarantine enforcing zero outbound network connections during offline operations with automated socket verification tests.

</domain>

<decisions>
## Implementation Decisions

### 1. Canonical Legal Entity & Document Identity Scheme
- **D-01 (Hybrid Model)**: Use a human-readable, self-describing Canonical URN as human-facing identity (e.g. `dhnx:in:court:sci:2024:insc:123`, `dhnx:in:act:central:1996:26:s34`) paired with a derived deterministic UUIDv5 (or truncated SHA-256) as the primary database key and graph node key.
- **D-02 (Citation Aliases Table)**: Official Neutral Citations (e.g. `2024 INSC 123`) or e-Courts CNR numbers serve as the primary URN anchor. All alternate reporter citations (SCC, AIR, SCR, SCR Diary No) are recorded in an indexed `citation_aliases` table mapping to the primary entity ID, keeping aliases cleanly decoupled from canonical entity records.
- **D-03 (Two-Tier Granularity)**: Canonical URNs are assigned at Document and Section level (`dhnx:in:judgment:sci:2024:insc:123` and `dhnx:in:act:central:1996:26:s34`), with standard fragment identifiers for paragraphs (`...#p45`) and clauses (`...#cl_a`).
- **D-04 (Composite Grounding & Quarantine)**: Identity resolution never relies on citations alone. Ground truth is anchored by composite tuples `(court, case_type, case_number, year)` under the hood. Ambiguous, conflicting, or unassigned legacy citations are routed to an explicit quarantine queue (`quarantine_records`) rather than corrupting canonical identity tables.

### 2. Local Raw Vault & Sidecar Metadata
- **D-05 (Hybrid Hierarchical Layout)**: Store raw documents in a structured, content-addressed hierarchy:  
  `data/vault/{jurisdiction}/{doc_type}/{year}/{sha256[:2]}/{sha256}.{ext}`  
  (e.g., `data/vault/in-sci/judgment/2024/a3/a3f4e8b1...pdf`). This provides directory balance on Windows filesystems, partition isolation per court/state, and easy backup/inspection.
- **D-06 (Sidecar Metadata Schema)**: Every raw vault file is paired with an immutable `.meta.json` sidecar capturing:
  - `sha256`: Hexadecimal content digest.
  - `file_size_bytes`: Integer byte count.
  - `mime_type`: e.g. `application/pdf`, `text/html`.
  - `acquisition_timestamp`: ISO 8601 UTC string.
  - `source_url`: Canonical source URL where document was acquired.
  - `collector_version`: Semantic version string of the collector.
  - `collection_method`: e.g. `DIRECT_DOWNLOAD`, `API_STREAM`, `MANUAL_IMPORT`.
  - `access_condition`: Licensing or public access terms.
- **D-07 (Automated Vault Audit)**: Provide an offline verification CLI/utility that streams through all vault directories, re-calculates SHA-256 digests, compares against sidecars and SQLite records, and outputs a structured integrity audit report with any detected corruptions, bitrot, or missing sidecars.

### 3. Air-Gap Quarantine & Offline Verification
- **D-08 (Network Module Quarantine)**: Network libraries (`httpx`, `urllib`, `requests`) are strictly quarantined inside the `dharanex.collectors` module. No other module (core, vault, schemas, parsers, storage, intelligence) is permitted to import or invoke networking code.
- **D-09 (Socket Monkeypatching Tests)**: Implement automated pytest fixtures that intercept `socket.socket.connect` and `socket.create_connection`. Test suites for identity generation, vault ingestion, metadata persistence, and audit verification run with this fixture enabled, failing immediately if any socket connection is attempted.
- **D-10 (Controlled Acquisition Boundary)**: Acquisition components run only when explicitly invoked with designated source URLs and polite rate-limits. All subsequent stages (vault storage, hashing, metadata writing, schema validation) operate 100% offline.

### 4. Integrity vs Authenticity vs Precedential Authority State Machine
- **D-11 (Three-Layer Status Separation)**: The schema and metadata records enforce three distinct, non-conflated lifecycle dimensions:
  1. *Physical Integrity*: `integrity_verified: bool` (verified solely via SHA-256 match against raw vault bytes).
  2. *Source Authenticity*: `authenticity_tier: Enum` (`OFFICIAL_PRIMARY` for official court/India Code portals, `VERIFIED_PUBLIC_ARCHIVE` for verified open archives, `SECONDARY_DISCOVERY` for unverified mirrors). Includes optional digital signature verification timestamp.
  3. *Precedential Authority*: `precedential_status: Enum` (`REPORTED_BINDING`, `PER_INCURIAM`, `OVERRULED`, `DISTINGUISHED`, `UNDER_REVIEW`). Precedential status is never inferred from file checksums or download success.

### 5. Storage Architecture
- **D-12 (SQLite Canonical Authority)**: SQLite (`dharanex.db`) operating in WAL mode serves as the single canonical relational authority for document metadata, entity IDs, provenance records, and audit logs. Clean repository patterns abstract all database operations.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing:**

- `.planning/PROJECT.md` — Project context, hardware limits (16 GB RAM, 2 GB VRAM MX450, Windows 11), core values.
- `.planning/REQUIREMENTS.md` — v1 requirements (ID-01, ID-02, PROV-01, PROV-02, PROV-03, VAULT-01, VAULT-02, VAULT-03, AIR-01).
- `.planning/ROADMAP.md` — Phase 1 scope and success criteria.
- `.planning/research/SUMMARY.md` — Architectural patterns, stack decisions, and domain pitfall mitigations.
- `.planning/research/STACK.md` — Recommended versions (Python 3.11, Pydantic 2.6+, SQLite 3.45+).
- `.planning/research/ARCHITECTURE.md` — Vault layout, component boundaries, and directory layout.
- `.planning/research/PITFALLS.md` — Pitfalls 1 (Integrity vs Authenticity), 5 (Memory bounds), 7 (Network leakage).

</canonical_refs>

<code_context>
## Existing Code Insights

### Greenfield Workspace
- No prior production code exists outside `.agent/` and `.planning/`.
- Clean setup with Python 3.11 on Windows 11.
- Initial directory structure will be established under `src/dharanex/` and `tests/`.

</code_context>

<specifics>
## Specific Ideas

- "We are building production-quality foundations through a vertical MVP, not a disposable prototype."
- All identity generators and URN parsers must be bidirectional: `parse_urn(urn) -> EntityTuple` and `generate_urn(EntityTuple) -> urn`.
- Test suite must run cleanly on Windows 11 with both forward and backward path separators handled robustly (`pathlib.Path`).
- Vault operations must use atomic file writes (write to temporary file on same volume, then atomic rename) to prevent partial files during crashes.

</specifics>

<deferred>
## Deferred Ideas

- High-speed semantic embedding indexing and vector daemons (deferred to Phase 2).
- Automatic OCR fallback integration for scanned PDFs (Phase 3).
- Mass crawler adapters for all 25 High Courts (Phase 2).
- Full judicial treatment NLP extraction (Phase 2).

</deferred>

---

*Phase: 1-Foundation, Provenance Vault & Identity Architecture*  
*Context gathered: 2026-11-19*
