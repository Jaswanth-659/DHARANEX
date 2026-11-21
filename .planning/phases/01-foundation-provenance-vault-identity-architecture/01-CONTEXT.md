# Phase 1: Foundation, Provenance Vault & Identity Architecture - Context

**Gathered:** 2026-11-19  
**Status:** Ready for planning  
**Last Revised:** 2026-11-19 (Architectural Corrections Applied)

<domain>
## Phase Boundary

Phase 1 establishes the production-quality core data architecture, stable legal identity system, content-addressed cryptographic raw document vault, immutable acquisition provenance tracking, and air-gapped network boundary enforcement with automated tests. This is a foundational vertical slice that underpins all downstream legal intelligence, statutory parsing, and knowledge graph construction.

Requirements covered:
- **ID-01**: Deterministic, stable canonical identifiers for legal entities across Indian jurisdictions.
- **ID-02**: Normalization and linking of disparate Indian citation systems (Neutral Citation, CNR, AIR, SCC, SCR).
- **PROV-01**: SHA-256 cryptographic checksum computation and verification for raw document integrity.
- **PROV-02**: Immutable acquisition provenance records (source URL, acquisition timestamp, collector version, licensing metadata, verification evidence).
- **PROV-03**: Explicit separation between file integrity, source classification, digital authenticity, and relational judicial treatment.
- **VAULT-01**: Content-addressed local filesystem vault organized by jurisdiction, document type, year, and SHA-256 prefix.
- **VAULT-02**: Metadata sidecar files (`.meta.json`) stored alongside raw artifacts as reproducible exports.
- **VAULT-03**: Automated vault integrity audit engine verifying files against hashes and SQLite canonical authority to detect corruption, bitrot, or discrepancy.
- **AIR-01**: Strict architectural quarantine enforcing zero outbound network connections during offline operations with automated socket and DNS verification tests.

</domain>

<decisions>
## Implementation Decisions

### 1. Canonical Legal Entity & Document Identity Scheme
- **D-01 (Internal Canonical Identity vs External Aliases)**:
  - Canonical identity must derive from a stable, normalized **internal legal identity key**, NOT solely from an external neutral citation, CNR, or reporter string.
  - Neutral citations, e-Courts CNRs, AIR, SCC, and SCR numbers are external identifiers and aliases.
  - A CNR identifies a court case record, NOT a specific judgment (a single case often yields multiple interim orders, bail decisions, and final judgments).
  - Individual judicial decisions and orders within a case are independently identifiable by including court, case identifier, decision date, decision/order type, and sub-ordinal index (e.g., `dhnx:in:decision:sci:2024:ca_1234_2020:order:2024-01-15:1`).
  - Internal deterministic UUIDv5 is derived from the normalized internal legal identity key using the fixed DHARANEX namespace.
- **D-02 (Scoped Citation Aliases & Conflict Preservation)**:
  - External citations are mapped to canonical decisions via an indexed `citation_aliases` table.
  - Remove global uniqueness on `citation_normalized`. Uniqueness is scoped to `(jurisdiction, citation_type, citation_normalized, decision_id)` to preserve historical conflicts, conflicting reporter pagination, corrections, and multiple aliases without silent overwrites.
  - Always store the raw original citation string alongside the normalized form.
- **D-03 (Two-Tier Granularity)**: Canonical URNs are assigned at Decision/Statute/Section container level, with standard URI fragment identifiers for paragraphs (`...#p45`) and clauses (`...#cl_a`).
- **D-04 (Composite Grounding & Quarantine)**: Composite case tuples `(court, case_type, case_number, year)` serve as grounding evidence, not guaranteed unique judgment IDs. Ambiguous, conflicting, or unassigned citations are routed to an explicit quarantine queue (`quarantine_records`) with structured reason codes.

### 2. Local Raw Vault & Sidecar Authority
- **D-05 (Content Objects Separated from Acquisition Records)**:
  - Separate physical content objects (`content_objects` keyed by SHA-256) from acquisition events (`acquisition_records`). Multiple acquisition attempts or sources for identical file bytes are preserved without discarding acquisition provenance.
  - Physical layout: `data/vault/{jurisdiction}/{doc_type}/{year}/{sha256[:2]}/{sha256}.{ext}`.
- **D-06 (Sidecars as Reproducible Exports)**:
  - SQLite is the single canonical metadata authority.
  - Sidecars (`.meta.json`) are reproducible metadata exports providing vault self-description, NOT competing authorities.
  - Sidecars capture SHA-256, byte count, MIME type, acquisition timestamp, canonical URL, collector version, collection method, structured licensing/reuse metadata, and digital signature status.
- **D-07 (Automated Vault & Database Audit)**: Provide an offline verification CLI/utility that streams through vault files, re-calculates SHA-256 digests, and cross-checks filesystem artifacts against SQLite canonical records. Any discrepancy is flagged and reported, never silently overwritten.

### 3. Air-Gap Quarantine & Offline Verification
- **D-08 (Network Module Quarantine)**: Network libraries (`httpx`, `urllib`, `requests`) are strictly quarantined inside `dharanex.collectors`. No downstream processing module is permitted to import or invoke networking code.
- **D-09 (Socket & DNS Interception Tests)**: Implement automated pytest fixtures intercepting `socket.socket.connect`, `socket.create_connection`, `socket.getaddrinfo`, and `socket.gethostbyname` to verify that offline processing never triggers direct or indirect network calls.
- **D-10 (Controlled Acquisition Boundary)**: Controlled online acquisition is explicitly permitted inside `dharanex.collectors`. All subsequent parsing, normalization, storage, and retrieval operate 100% offline. AST and socket interception are treated as testing safeguards, not an OS-level sandbox boundary.

### 4. Integrity, Authenticity & Precedential Authority Decoupling
- **D-11 (Three-Layer Status Separation)**:
  1. *Physical Integrity*: `integrity_verified: bool` (verified strictly via SHA-256 match against raw vault bytes).
  2. *Source Classification*: `source_tier: Enum` (`OFFICIAL_PRIMARY`, `VERIFIED_PUBLIC_ARCHIVE`, `SECONDARY_DISCOVERY`). Source classification does not prove file authenticity.
  3. *Digital Authenticity / Signature*: `signature_status: Enum` (`UNVERIFIED`, `VALID_DIGITAL_SIGNATURE`, `INVALID_SIGNATURE`, `NOT_APPLICABLE`), with verification timestamp and certificate metadata.
  4. *Precedential Authority*: Authority is `UNASSESSED` / `UNKNOWN` in Phase 1 metadata. Authority is never inferred from source tier or file integrity.
- **D-12 (Judicial Treatment as Relational Evidence)**:
  - Remove `AFFIRMED`, `DISTINGUISHED`, `OVERRULED`, and `PER_INCURIAM` from document lifecycle status enums.
  - Model judicial treatment as evidence-backed relationship records linking a source judgment to a target judgment, capturing specific paragraphs, treatment type, date, extraction method, and verification status.

### 5. Storage Architecture & Licensing
- **D-13 (SQLite Canonical Authority)**: SQLite (`dharanex.db`) operating in WAL mode serves as the single canonical relational authority.
- **D-14 (Structured Licensing & Reuse Metadata)**: Provenance records must capture licensing and reuse conditions (e.g. Open Government Data License - India, Court Public Domain, Crown/Government Copyright) and preserve immutable historical audit records.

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
- `.planning/research/PITFALLS.md` — Pitfalls 1 (Integrity vs Authenticity), 2 (Citations != Favorable Precedents), 5 (Memory bounds), 7 (Network leakage).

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
- Test suite must run cleanly on Windows 11 with `pathlib.Path` handling both forward and backward slashes.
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
*Context gathered: 2026-11-19 (Revised)*
