---
phase: 03-canonical-document-modeling-extraction-engine
plan: 02
subsystem: parsers
tags: [pdfplumber, pypdf, beautifulsoup4, indiacode, judgment-extraction]
requirements-completed:
  - PARSE-01
  - PARSE-02
completed: 2026-12-05
---

# Plan 03-02 Summary: Digital PDF Judgment & India Code Statute Parsers

- Implemented `PdfJudgmentExtractor` (`src/dharanex/parsers/pdf_judgment.py`) using `pdfplumber` + `pypdf` fallback to extract court, coram, counsel, decision date, case numbers, neutral citations, cited statutes, and segmented paragraphs completely offline.
- Implemented `IndiaCodeStatuteParser` (`src/dharanex/parsers/indiacode_statute.py`) extracting act title, number/year, statement of objects, sections, sub-sections, schedules, and amendment footnotes.
- Verified by `tests/unit/test_pdf_judgment_parser.py` and `tests/unit/test_indiacode_parser.py`.
