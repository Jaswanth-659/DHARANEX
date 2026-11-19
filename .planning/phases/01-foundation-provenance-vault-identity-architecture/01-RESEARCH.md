# Phase 1: Foundation, Provenance Vault & Identity Architecture - Research

**Researched:** 2026-11-19  
**Domain:** Cryptographic Provenance, Content-Addressed Filesystem Vault, Legal Entity Identity & Air-Gap Enforcement  
**Confidence:** HIGH  

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01 (Hybrid Identity Model)**: Canonical URN as human-facing identity (e.g. `dhnx:in:court:sci:2024:insc:123`) paired with derived deterministic UUIDv5 (or truncated SHA-256) as the primary database key and graph node key.
- **D-02 (Citation Aliases Table)**: Official Neutral Citations (e.g. `2024 INSC 123`) or e-Courts CNR numbers serve as primary URN anchors. Alternate reporter citations (SCC, AIR, SCR, SCR Diary No) are stored in an indexed `citation_aliases` table pointing to the primary entity ID.
- **D-03 (Two-Tier Granularity)**: Canonical URNs at Document and Section level; fragment identifiers for paragraphs (`...#p45`) and clauses (`...#cl_a`).
- **D-04 (Composite Grounding & Quarantine)**: Ground truth is anchored by composite tuples `(court, case_type, case_number, year)`. Ambiguous or colliding legacy citations are routed to an explicit quarantine queue (`quarantine_records`) rather than corrupting canonical identity tables.
- **D-05 (Hybrid Hierarchical Vault)**: `data/vault/{jurisdiction}/{doc_type}/{year}/{sha256[:2]}/{sha256}.{ext}`.
- **D-06 (Sidecar Metadata Schema)**: Paired `.meta.json` sidecar capturing SHA-256, byte size, MIME type, acquisition timestamp, source URL, collector version, collection method, and access condition.
- **D-07 (Automated Vault Audit)**: Stream-based verification tool comparing filesystem SHA-256 digests against sidecars and SQLite records.
- **D-08 (Network Module Quarantine)**: Network libraries (`httpx`, `urllib`, `requests`) strictly isolated to the acquisition module; offline processing has zero networking code.
- **D-09 (Socket Verification Tests)**: Automated pytest fixture monkeypatching `socket.socket.connect` to guarantee zero network traffic during offline processing.
- **D-11 (Three-Layer Status Separation)**: Physical integrity (`integrity_verified`), Source authenticity (`authenticity_tier`), and Precedential authority (`precedential_status`) are strictly decoupled.
- **D-12 (SQLite Canonical Authority)**: SQLite (`dharanex.db`) in WAL mode as the single canonical relational authority.

### the agent's Discretion
- Concrete Python module naming, package layout, and class interfaces under `src/dharanex/`.
- Exact UUIDv5 namespace UUID (e.g. custom DNS or dedicated UUIDv5 namespace for DHARANEX).
- Atomic write implementation on Windows (using `tempfile.NamedTemporaryFile` + `os.replace` on the same drive).
- Test fixture design for air-gap socket interception.

### Deferred Ideas (OUT OF SCOPE)
- Mass crawler adapters for 25 High Courts (Phase 2).
- Digital PDF judgment parsing and OCR fallback (Phase 3).
- Point-in-time statutory versioning trees (Phase 4).
- Vector databases and local GGUF LLM inference (Phase 2 & Phase 5).

</user_constraints>

---

## Technical Research & Concrete Implementation Proposals

### 1. Hybrid Canonical Identity & Citation Disambiguation

#### Canonical URN Scheme
Standard URN syntax:
- Court Judgment: `dhnx:in:judgment:{court}:{year}:{citation_or_id}` (e.g., `dhnx:in:judgment:sci:2024:insc:123`)
- Central Statute: `dhnx:in:act:central:{year}:{act_num}` (e.g., `dhnx:in:act:central:1996:26`)
- Statutory Section: `dhnx:in:act:central:{year}:{act_num}:s{section}` (e.g., `dhnx:in:act:central:1996:26:s34`)
- Paragraph Fragment: `...#p{paragraph_num}` (e.g., `dhnx:in:judgment:sci:2024:insc:123#p42`)
- Clause Fragment: `...#cl_{clause_id}` (e.g., `dhnx:in:act:central:1996:26:s34#cl_2_a`)

#### Deterministic UUIDv5 Generation
Using Python standard library `uuid.uuid5`:
```python
import uuid

# Fixed namespace UUID for DHARANEX entity resolution (RFC 4122 compliant)
DHARANEX_NAMESPACE_UUID = uuid.UUID("d0b92d70-388b-4a5e-b816-018f6f59bf51")

def generate_entity_id(canonical_urn: str) -> str:
    """Derive deterministic UUIDv5 string from normalized canonical URN."""
    normalized_urn = canonical_urn.strip().lower()
    return str(uuid.uuid5(DHARANEX_NAMESPACE_UUID, normalized_urn))
```

#### Composite Tuple Grounding & Quarantine Mechanics
```python
from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class CaseCompositeKey:
    court: str        # e.g., "in:sci", "in:delhi_hc"
    case_type: str    # e.g., "Civil Appeal", "Writ Petition (Civil)"
    case_number: str  # e.g., "1234"
    year: int         # e.g., 2024

    def canonical_slug(self) -> str:
        clean_type = "".join(c if c.isalnum() else "_" for c in self.case_type.lower()).strip("_")
        return f"{self.court}:{clean_type}:{self.case_number}:{self.year}"
```
When an incoming record lacks a verified neutral citation or exhibits conflicting reporter citations, the system:
1. Computes the `CaseCompositeKey`.
2. Checks the `citation_aliases` table. If multiple disparate records claim the same citation, or if the case key matches multiple distinct judgment texts, the record is flagged with `status="QUARANTINED"` and written to `quarantine_records` table with a clear `quarantine_reason` (e.g., `DUPLICATE_CITATION_CONFLICT`, `UNVERIFIED_LEGACY_REPORTER`).
3. An audit log is emitted, preventing bad data from entering canonical identity tables.

---

### 2. Hybrid Hierarchical Vault & Atomic Windows Writes

#### Directory Layout
```
data/
└── vault/
    └── {jurisdiction}/       # e.g. "in-sci", "in-delhi", "in-central"
        └── {doc_type}/       # e.g. "judgment", "act", "gazette"
            └── {year}/       # e.g. "2024"
                └── {prefix}/ # First 2 chars of SHA-256 (e.g. "a3")
                    ├── {sha256}.pdf
                    └── {sha256}.meta.json
```

#### Windows Atomic File Write
On Windows, replacing an open file or crossing drive boundaries can trigger `PermissionError` or corruption. The vault manager must write to a temporary file in the *same target directory* before invoking `os.replace`:
```python
import os
import tempfile
import hashlib
from pathlib import Path

def atomic_vault_write(target_dir: Path, filename: str, content: bytes) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / filename
    
    # Write to temp file on the exact same directory/drive to ensure atomic rename
    with tempfile.NamedTemporaryFile(dir=target_dir, delete=False) as tmp:
        tmp.write(content)
        tmp_name = tmp.name
        
    try:
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise
    return target_path
```

#### Sidecar Schema (`.meta.json`)
```json
{
  "sha256": "a3f4e8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9",
  "file_size_bytes": 1048576,
  "mime_type": "application/pdf",
  "acquisition_timestamp": "2026-11-19T03:00:00Z",
  "source_url": "https://api.sci.gov.in/supremecourt/2024/123/123_2024_1_1501_49999_Judgement_15-Jan-2024.pdf",
  "collector_version": "0.1.0",
  "collection_method": "DIRECT_DOWNLOAD",
  "access_condition": "PUBLIC_DOMAIN_GOVERNMENT_PORTAL",
  "provenance_signature": null
}
```

---

### 3. Air-Gap Quarantine & Socket Verification Testing

#### Socket Monkeypatching Implementation
To strictly enforce and verify zero outbound network activity during offline processing:
```python
import socket
import pytest

class AirGapViolationError(RuntimeError):
    """Raised when an offline process attempts to open a network socket."""
    pass

@pytest.fixture
def enforce_air_gap(monkeypatch):
    """Fixture that blocks and records any socket connection attempts."""
    original_connect = socket.socket.connect

    def blocked_connect(self, address):
        # Allow loopback/IPC if explicitly required for local testing, otherwise block all
        host, port = address[0], address[1]
        raise AirGapViolationError(
            f"AIR-GAP VIOLATION: Unauthorized network attempt to {host}:{port} detected!"
        )

    monkeypatch.setattr(socket.socket, "connect", blocked_connect)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    monkeypatch.setenv("DO_NOT_TRACK", "1")
    yield
```

#### Architectural Import Boundaries
To prevent accidental leakage:
- `src/dharanex/core/` — Zero dependencies on networking or external services.
- `src/dharanex/vault/` — Pure local filesystem I/O (`pathlib`, `hashlib`, `shutil`).
- `src/dharanex/storage/` — SQLite standard library (`sqlite3`).
- `src/dharanex/collectors/` — The **ONLY** package where `httpx` is permitted. Tests will include an AST import linter asserting that no module outside `collectors/` imports `httpx`, `requests`, `urllib.request`, or `aiohttp`.

---

### 4. Integrity vs Authenticity vs Authority State Machine

```
┌────────────────────────────────────────────────────────────────────────┐
│ 1. FILE INTEGRITY DIMENSION (Cryptographic)                            │
├────────────────────────────────────────────────────────────────────────┤
│ SHA-256 match confirmed?                                              │
│ ├── True  ──> Status: INTEGRITY_VERIFIED                               │
│ └── False ──> Status: INTEGRITY_COMPROMISED (Corrupt / Bitrot)         │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │
┌──────────────────────────────────▼─────────────────────────────────────┐
│ 2. SOURCE AUTHENTICITY DIMENSION (Provenance Tier)                     │
├────────────────────────────────────────────────────────────────────────┤
│ Provenance Tier:                                                       │
│ ├── OFFICIAL_PRIMARY     (e-SCR, High Court portal, India Code)        │
│ ├── VERIFIED_PUBLIC_ARCH (Curated open archive with digital signature) │
│ └── SECONDARY_DISCOVERY  (Unofficial legal mirror / web scraping)      │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │
┌──────────────────────────────────▼─────────────────────────────────────┐
│ 3. JUDICIAL PRECEDENTIAL AUTHORITY DIMENSION (Legal Domain Status)     │
├────────────────────────────────────────────────────────────────────────┤
│ Precedential Status (Independent of File Integrity):                   │
│ ├── REPORTED_BINDING (Good law / authoritative precedent)             │
│ ├── AFFIRMED         (Explicitly approved by higher bench)             │
│ ├── DISTINGUISHED    (Limited in factual/legal application)           │
│ ├── PER_INCURIAM     (Rendered in ignorance of statute or precedent)   │
│ ├── OVERRULED        (Nullified by subsequent larger/higher bench)     │
│ └── UNDER_REVIEW     (Pending reconsideration / appeal)                │
└────────────────────────────────────────────────────────────────────────┘
```

---

## Architectural Responsibility Map for Phase 1

| Capability | Primary Module | Secondary Module | Rationale |
|------------|---------------|------------------|-----------|
| **Entity Identity & URN Generation** | `dharanex.core.identity` | `dharanex.storage.repositories` | Generates deterministic URNs and UUIDv5s in memory without database dependence. |
| **Citation Harmonization & Aliases** | `dharanex.core.citation` | `dharanex.storage` | Normalizes citations and tracks alias tables in SQLite. |
| **Vault Filesystem Preservation** | `dharanex.vault.manager` | `dharanex.core.provenance` | Handles directory sharding, atomic writes, and sidecar JSON files. |
| **Vault Integrity & Bitrot Audit** | `dharanex.vault.audit` | `dharanex.storage` | Traverses filesystem, calculates SHA-256, and cross-checks sidecars and database records. |
| **Air-Gap Verification** | `dharanex.core.airgap` | `tests.fixtures.airgap` | Provides socket interception fixtures and import-boundary linting. |
| **SQLite Canonical Storage** | `dharanex.storage.db` | `dharanex.storage.schema` | Manages SQLite connection, WAL mode, migrations, and tables. |

---

## Plan Decomposition

To deliver Phase 1 as an actionable, testable vertical MVP with zero fluff:
- **Plan 01-01**: **Core Legal Identity, Citation Normalization & Composite Grounding**
  - Canonical URN generation (`parse_urn`, `generate_urn`).
  - Deterministic UUIDv5 derivation.
  - Composite tuple keys `(court, case_type, case_number, year)`.
  - Citation aliases model and quarantine data structures.
  - Automated unit test suite with 100% test coverage.
- **Plan 01-02**: **Content-Addressed Filesystem Vault, Sidecar Metadata & Integrity Audit Engine**
  - Hybrid hierarchical vault storage manager (`data/vault/{jurisdiction}/{doc_type}/{year}/{prefix}/{sha256}.{ext}`).
  - Atomic file write with Windows compatibility.
  - Metadata sidecar (`.meta.json`) schema and reader/writer.
  - Stream-based vault audit tool detecting corruption, bitrot, or missing sidecars.
  - Automated tests verifying file preservation, hashing, and tampering detection.
- **Plan 01-03**: **SQLite Metadata Authority, Three-Tier Status Engine & Air-Gap Enforcement**
  - SQLite WAL database manager, migrations, and tables (`documents`, `provenance_records`, `citation_aliases`, `quarantine_records`).
  - Repository interfaces for storing and querying entities, provenance, and aliases.
  - Three-tier status representation (`integrity_verified`, `authenticity_tier`, `precedential_status`).
  - Air-gap socket interception test fixture and automated import-boundary linter.
  - End-to-end integration test uniting identity, vault storage, SQLite persistence, and offline verification.
