---
phase: 02-national-source-registry-extensible-adapter-framework
plan: 03
subsystem: connectors
tags: [sci-scr, indiacode, dspace, integration-test]
requirements-completed:
  - ADAPT-03
  - REG-03
completed: 2026-12-02
---

# Plan 02-03 Summary: Primary Source Connectors & Phase 2 Integration

**Implemented `SciScrCollector` (`scr.sci.gov.in`) and `IndiaCodeCollector` (`indiacode.nic.in` DSpace), supporting controlled fetch, offline local-import mode, and automatic `COVERAGE_GAP` logging.**

- Implemented `IndiaCodeCollector` (`src/dharanex/collectors/indiacode.py`) with DSpace `/handle/` & `/bitstream/` URL discovery and offline local-import mode.
- Implemented `SciScrCollector` (`src/dharanex/collectors/sci_scr.py`) with SCR portal fetch and offline local-import mode.
- Verified by `tests/unit/test_connectors.py` (5/5 passing) and `tests/integration/test_phase2_pipeline.py` (1/1 passing); full suite 57/57 passing.
