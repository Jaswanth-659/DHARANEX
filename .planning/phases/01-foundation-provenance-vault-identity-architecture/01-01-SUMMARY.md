---
phase: 01-foundation-provenance-vault-identity-architecture
plan: 01
subsystem: identity
tags: [urn, uuidv5, citation-normalization, scoped-aliasing, quarantine, pydantic]

requires: []
provides:
  - Canonical legal entity URN generation and parsing with two-tier fragment support
  - Deterministic RFC 4122 UUIDv5 generator anchored to internal canonical keys
  - Citation normalizer for SCI neutral, HC neutral, e-Courts CNR, SCC, and AIR citations
  - CitationAlias model with scoped uniqueness (jurisdiction, citation_type, citation_normalized, decision_id)
  - CaseCompositeKey grounding evidence structure
  - QuarantineRecord and QuarantineReason for unresolvable/ambiguous citations
affects:
  - 01-02-PLAN
  - 01-03-PLAN
  - downstream-parsers
  - downstream-storage

tech-stack:
  added:
    - pydantic>=2.6.0
    - pytest>=8.0.0
  patterns:
    - Internal canonical decision URN: dhnx:in:decision:{jurisdiction}:{case_slug}:{date}:{type}:{ordinal}
    - RFC 4122 UUIDv5 derived from internal canonical legal keys with fixed namespace
    - Scoped citation alias uniqueness preserving legacy conflicts and raw original strings
    - Two-tier fragment identifier isolation (#p45, #cl_a)

key-files:
  created:
    - pyproject.toml
    - src/dharanex/__init__.py
    - src/dharanex/core/__init__.py
    - src/dharanex/core/identity.py
    - src/dharanex/core/citation.py
    - tests/__init__.py
    - tests/unit/__init__.py
    - tests/unit/test_identity.py
    - tests/unit/test_citation.py

key-decisions:
  - "D-01: Canonical identity derived from internal normalized decision key (court:slug:date:type:ordinal), not from external citations or CNRs"
  - "D-02: Citation alias uniqueness scoped to (jurisdiction, citation_type, citation_normalized, decision_id), preserving raw strings and historical conflicts"
  - "D-03: Two-tier container URNs with URI fragment identifiers for paragraphs and clauses"
  - "D-04: Composite case tuples as grounding evidence with explicit quarantine queue"

requirements-completed:
  - ID-01
  - ID-02

duration: 15min
completed: 2026-11-22
---

# Plan 01-01 Summary: Foundation Identity & Citation Engine

**Deterministic internal legal identity generation and Indian citation normalization engine established with complete decoupling of internal legal identities from external reporter aliases.**

## Performance

- **Duration:** 15 min
- **Tasks:** 2 completed
- **Tests:** 15 passed (100% pass rate)
- **Files created:** 9

## Accomplishments

1. **Internal Canonical Identity Engine (Task 1):**
   - Implemented `generate_internal_decision_urn`, `generate_statute_urn`, `parse_canonical_urn`, and `derive_entity_uuid`.
   - Guaranteed that multiple decisions/orders within the same case on the same date produce distinct, collision-free canonical URNs and deterministic UUIDv5 identifiers.
   - Implemented two-tier URN resolution separating container identities from paragraph/clause fragments (`#p45`, `#cl_2_a`).

2. **Citation Normalizer & Scoped Aliasing (Task 2):**
   - Implemented `normalize_citation` supporting Supreme Court Neutral Citations (`2024 INSC 123`), High Court Neutral Citations (`2024:DHC:1234`, `2023:BHC-OS:5678`), 16-character e-Courts CNRs (`DLHC010000012024`), and law reporters (SCC, AIR, SCR).
   - Preserved original raw citation strings in `CitationAlias.citation_raw` while storing clean forms in `citation_normalized`.
   - Enforced scoped uniqueness (`jurisdiction`, `citation_type`, `citation_normalized`, `decision_id`), preventing collisions when two decisions share identical reporter pagination.
   - Built `CaseCompositeKey` grounding evidence structure and `QuarantineRecord` routing.

## Task Commits

1. **Task 1 & Task 2:** `db9f9be` (feat(core): implement legal identity engine, citation normalizer, and scoped aliasing)
2. **Maintenance:** `5e6a6c4`, `886a628` (chore: add .gitignore and clean pycache)

## Deviations from Plan

- Minor adjustment during TDD: segment count check in `parse_canonical_urn` updated to 8 segments for `dhnx:in:decision:...` format.
