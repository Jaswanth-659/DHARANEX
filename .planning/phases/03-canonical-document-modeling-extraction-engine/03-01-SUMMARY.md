---
phase: 03-canonical-document-modeling-extraction-engine
plan: 01
subsystem: schemas
tags: [pydantic, segmentation, urn-fragments, three-layer-separation]
requirements-completed:
  - SCHEMA-01
  - SCHEMA-02
completed: 2026-12-05
---

# Plan 03-01 Summary: Canonical Document Schemas & Segmenter

- Implemented `RawSourceRef`, `ExtractedJudgment`, `ExtractedStatute`, `VerifiedRelationshipRef`, `CanonicalJudgmentRecord`, and `CanonicalStatuteRecord` in `src/dharanex/schemas/documents.py`.
- Implemented `segment_judgment_paragraphs` and `segment_statute_sections` in `src/dharanex/parsers/segmenter.py` with Phase 1 two-tier URN fragments (`#pN`, `#sN`, `#cl_id`), headings, verbatim quotes, and amendment footnotes.
- Verified by `tests/unit/test_schemas_and_segmenter.py` (3/3 passing).
