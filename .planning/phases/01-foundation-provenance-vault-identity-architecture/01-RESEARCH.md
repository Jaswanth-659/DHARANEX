# Phase 1: Foundation, Provenance Vault & Identity Architecture - Research

**Researched:** 2026-11-19  
**Domain:** Cryptographic Provenance, Content-Addressed Filesystem Vault, Legal Entity Identity & Air-Gap Enforcement  
**Confidence:** HIGH  
**Last Revised:** 2026-11-19 (Architectural Corrections Applied)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01 (Internal Canonical Identity vs External Aliases)**: Canonical identity derives from a stable, normalized internal legal identity key (court, normalized case identifier, decision date, decision/order type, sub-ordinal index), NOT solely from external neutral citations or CNRs. External citations/CNRs are mapped as aliases. Internal deterministic UUIDv5 derives from this internal key.
- **D-02 (Scoped Citation Aliases & Conflict Preservation)**: No global uniqueness on `citation_normalized`. Uniqueness is scoped to `(jurisdiction, citation_type, citation_normalized, decision_id)`. Raw citations are preserved alongside normalized citations. Conflicting aliases and quarantine records are preserved without silent overwriting.
- **D-03 (Two-Tier Granularity)**: Canonical URNs at Decision, Statute, and Section container level; fragment identifiers for paragraphs (`...#p45`) and clauses (`...#cl_a`).
- **D-04 (Composite Grounding & Quarantine)**: Case composite tuples `(court, case_type, case_number, year)` serve as grounding evidence, not guaranteed unique judgment IDs. Ambiguities route to `quarantine_records`.
- **D-05 (Content Objects Separated from Acquisition Records)**: Identical byte payloads share a single `content_objects` entry by SHA-256, but each acquisition event preserves its distinct `acquisition_records` (source URL, timestamp, collector version, licensing/reuse metadata, verification evidence).
- **D-06 (Sidecars as Reproducible Exports)**: SQLite is the single canonical metadata authority. Sidecars (`.meta.json`) are reproducible exports. Any discrepancies between sidecar and SQLite are flagged by audit tools.
- **D-07 (Automated Vault Audit)**: Stream-based verification tool comparing filesystem SHA-256 digests against SQLite canonical records and detecting sidecar discrepancies.
- **D-08 (Network Module Quarantine)**: Network libraries (`httpx`, `urllib`, `requests`) strictly isolated to `dharanex.collectors`.
- **D-09 (Socket & DNS Interception Tests)**: Automated pytest fixtures intercepting `socket.connect` and DNS lookups (`getaddrinfo`, `gethostbyname`) to verify zero outbound network calls during offline processing.
- **D-10 (Controlled Acquisition Boundary)**: Controlled online acquisition is explicitly permitted inside `dharanex.collectors`. All subsequent parsing, normalization, storage, and retrieval operate 100% offline. AST and socket interception are test safeguards, not OS-level sandboxes.
- **D-11 (Three-Layer Status Separation)**: Physical integrity (`integrity_verified`), Source classification (`source_tier`), and Digital signature authenticity (`signature_status`) are distinct. Precedential authority is `UNASSESSED` / `UNKNOWN` in Phase 1 metadata.
- **D-12 (Judicial Treatment as Relational Evidence)**: Remove `AFFIRMED`, `DISTINGUISHED`, `OVERRULED`, and `PER_INCURIAM` from document lifecycle status enums. Model judicial treatment as evidence-backed relationship records between source and target judgments.
- **D-13 (SQLite Canonical Authority)**: SQLite (`dharanex.db`) in WAL mode as the single canonical relational authority.
- **D-14 (Structured Licensing & Reuse Metadata)**: Provenance records capture licensing and reuse conditions and preserve immutable historical audit records.

</user_constraints>

---

## Technical Research & Concrete Implementation Models

### 1. Internal Canonical Legal Identity vs External Citation Aliases

#### Why Neutral Citations and CNRs Cannot Be the Internal Primary Key
1. **CNR is a Case Number, Not a Decision Identifier:** An Indian litigation matter under a single 16-character CNR (e.g., `DLHC010000012024`) frequently produces multiple interim orders, injunctions, procedural rulings, bail orders, and final judgments across months or years. A CNR cannot identify a single judgment.
2. **Neutral Citations are External Reporter Aliases:** Neutral citations (e.g. `2024 INSC 123` or `2024:DHC:1234`) are assigned post-judgment by court registries or digital reporting cells. A judgment exists as an authoritative judicial act on its date of pronouncement, regardless of whether a neutral citation has been assigned or indexed.
3. **Law Reporters (SCC, AIR, SCR):** Published by private or government law reporters with distinct volume numbers and page pagination, often assigned months after delivery.

#### Internal Canonical Identity Scheme
The internal canonical URN and UUIDv5 are anchored by an immutable legal decision key:
```
dhnx:in:decision:{jurisdiction}:{case_slug}:{decision_date}:{decision_type}:{ordinal}
```
- Example Final Judgment: `dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1`
- Example Interim Order on same date: `dhnx:in:decision:sci:ca_1234_2020:2024-01-15:order:1`
- Central Act: `dhnx:in:act:central:1996:26`
- Statutory Section: `dhnx:in:act:central:1996:26:s34`
- Paragraph Fragment: `dhnx:in:decision:sci:ca_1234_2020:2024-01-15:judgment:1#p42`

#### Deterministic UUIDv5 Generation
```python
import uuid

DHARANEX_NAMESPACE_UUID = uuid.UUID("d0b92d70-388b-4a5e-b816-018f6f59bf51")

def derive_internal_entity_id(internal_canonical_key: str) -> str:
    """Derive deterministic UUIDv5 string from normalized internal canonical key."""
    normalized_key = internal_canonical_key.strip().lower()
    return str(uuid.uuid5(DHARANEX_NAMESPACE_UUID, normalized_key))
```

#### Scoped Citation Aliases Table (No Global Unique Constraint)
A single citation string (e.g., in legacy reporters) may have errata, volume collisions, or conflicting claims. Uniqueness must be scoped to `(jurisdiction, citation_type, citation_normalized, decision_id)`:
```sql
CREATE TABLE citation_aliases (
    id TEXT PRIMARY KEY,                       -- UUIDv5 of alias record
    decision_id TEXT NOT NULL,                 -- Foreign key to documents/decisions
    jurisdiction TEXT NOT NULL,                -- e.g. "in-sci", "in-delhi"
    citation_type TEXT NOT NULL,               -- NEUTRAL_SCI, NEUTRAL_HC, CNR, REPORTER_AIR, etc.
    citation_raw TEXT NOT NULL,                -- Original raw string as published
    citation_normalized TEXT NOT NULL,         -- Uppercase stripped string
    is_primary_external_id INTEGER NOT NULL DEFAULT 0, -- 1 if official neutral citation or CNR
    source_attribution TEXT,                   -- Where this alias mapping was discovered
    created_at TEXT NOT NULL,
    FOREIGN KEY (decision_id) REFERENCES decisions(id) ON DELETE CASCADE,
    UNIQUE (jurisdiction, citation_type, citation_normalized, decision_id)
);
```

---

### 2. Separation of Content Objects from Acquisition Records

When two independent acquisition runs download identical PDF bytes (or when two courts host the same identical order), the raw byte payload on disk is deduplicated by SHA-256, but **every acquisition event's provenance is preserved independently**:

```sql
-- Physical content object stored in filesystem vault
CREATE TABLE content_objects (
    sha256 TEXT PRIMARY KEY,                   -- Content hash (lowercase hex)
    file_size_bytes INTEGER NOT NULL,          -- Exact byte count
    mime_type TEXT NOT NULL,                   -- e.g. application/pdf, text/html
    vault_relative_path TEXT NOT NULL,         -- Path within data/vault/
    integrity_verified_at TEXT NOT NULL,       -- Last successful SHA-256 verify timestamp
    created_at TEXT NOT NULL
);

-- Independent acquisition provenance records
CREATE TABLE acquisition_records (
    id TEXT PRIMARY KEY,                       -- UUIDv5
    sha256 TEXT NOT NULL,                      -- References content_objects(sha256)
    source_url TEXT NOT NULL,                  -- Canonical acquisition URL
    acquisition_timestamp TEXT NOT NULL,       -- ISO 8601 UTC
    collector_name TEXT NOT NULL,              -- e.g. "sci_escr_collector"
    collector_version TEXT NOT NULL,           -- e.g. "0.1.0"
    collection_method TEXT NOT NULL,           -- DIRECT_DOWNLOAD, API_STREAM, MANUAL_IMPORT
    source_tier TEXT NOT NULL,                 -- OFFICIAL_PRIMARY, VERIFIED_PUBLIC_ARCHIVE, etc.
    http_status INTEGER,                       -- e.g. 200
    http_etag TEXT,
    http_last_modified TEXT,
    license_type TEXT NOT NULL,                -- e.g. "OGDL_INDIA", "PUBLIC_DOMAIN_GOV"
    license_terms_url TEXT,
    signature_status TEXT NOT NULL DEFAULT 'UNVERIFIED', -- UNVERIFIED, VALID, INVALID, NA
    signature_evidence TEXT,                   -- JSON string of PKI / signer details if available
    created_at TEXT NOT NULL,
    FOREIGN KEY (sha256) REFERENCES content_objects(sha256)
);
```

---

### 3. Decoupling Status: Integrity, Authenticity, and Judicial Treatment

#### Status Dimensions (Orthogonal, Never Conflated)
1. **Physical Integrity (`integrity_verified: bool`):**
   - Verified solely by reading bytes from disk and re-computing `hashlib.sha256()`.
   - Proves file has not suffered bitrot or modification since acquisition.
2. **Source Classification (`source_tier: Enum`):**
   - `OFFICIAL_PRIMARY` (e.g. `sci.gov.in`, `indiacode.nic.in`, official e-Gazette).
   - `VERIFIED_PUBLIC_ARCHIVE` (curated repositories with published provenance).
   - `SECONDARY_DISCOVERY` (unverified third-party mirrors, legal blogs).
   - *Crucial Rule:* Being from an official source does NOT prove a file is digitally signed or unaltered.
3. **Digital Signature Authenticity (`signature_status: Enum`):**
   - `UNVERIFIED`: Not yet checked or signature verification not attempted.
   - `VALID_DIGITAL_SIGNATURE`: Cryptographic PKI signature verified against official court/gazette certificate.
   - `INVALID_SIGNATURE`: Signature check failed.
   - `NOT_APPLICABLE`: Document format does not support digital signatures.
4. **Precedential Authority Status:**
   - In Phase 1 document metadata, authority status defaults to `UNASSESSED` / `UNKNOWN`.
   - Never infer binding authority from authenticity tier or file integrity.

#### Judicial Treatment as Evidence-Backed Relationship Records
Judicial treatment (`AFFIRMED`, `DISTINGUISHED`, `OVERRULED`, `PER_INCURIAM`) is a relational fact between two decisions:
```sql
CREATE TABLE judicial_treatments (
    id TEXT PRIMARY KEY,
    source_decision_id TEXT NOT NULL,          -- The decision expressing the treatment
    target_decision_id TEXT NOT NULL,          -- The decision being treated
    treatment_type TEXT NOT NULL,              -- AFFIRMED, DISTINGUISHED, OVERRULED, DOUBTED, CITED_NEUTRAL
    source_paragraphs TEXT,                    -- e.g. "para 24-26"
    treatment_date TEXT NOT NULL,              -- Date treatment occurred
    extraction_method TEXT NOT NULL,           -- MANUAL_EDITORIAL, RULE_BASED_NLP, GRAPH_INFERENCE
    verification_status TEXT NOT NULL,         -- UNVERIFIED, EDITORIALLY_CONFIRMED
    notes TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (source_decision_id) REFERENCES decisions(id),
    FOREIGN KEY (target_decision_id) REFERENCES decisions(id)
);
```

---

### 4. Sidecars as Reproducible Exports (SQLite as Single Canonical Authority)

1. SQLite is the **sole system of record**.
2. Sidecars (`.meta.json`) in `data/vault/` are deterministic exports produced for self-describing archives and offline file transfers.
3. The vault audit engine compares sidecars against SQLite. If a discrepancy exists (e.g. sidecar says URL A, SQLite says URL B), the audit flags a `METADATA_DISCREPANCY` and logs an alert. It **never** silently overwrites the database or the sidecar.

---

### 5. Strengthened Offline Verification & Network Safeguards

1. **Permitted Acquisition Zone:** Network operations are allowed exclusively within `src/dharanex/collectors/` when explicit fetch tasks run.
2. **Quarantine in Downstream Modules:** No module in `core/`, `vault/`, `storage/`, `schemas/`, `parsers/`, or `intelligence/` may initiate network traffic.
3. **Automated Test Safeguards:**
   - AST linter: Scans python abstract syntax trees across all non-collector code, asserting no imports of `httpx`, `requests`, `urllib`, `aiohttp`, or `urllib3`.
   - Comprehensive Socket & DNS interception fixture in pytest:
     - Patches `socket.socket.connect`.
     - Patches `socket.socket.bind`.
     - Patches `socket.getaddrinfo` and `socket.gethostbyname` to catch DNS resolution attempts.
     - Sets offline environment flags (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `DO_NOT_TRACK=1`).
   - Clear architectural documentation noting that AST and socket monkeypatching are testing safeguards, not an OS-level kernel sandbox.
