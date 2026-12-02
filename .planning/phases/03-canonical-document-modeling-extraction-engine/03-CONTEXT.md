# Phase 3: Canonical Document Modeling & Extraction Engine - Context

**Gathered:** 2026-12-02  
**Status:** Ready for planning  

<domain>
## Phase Boundary

Phase 3 defines canonical Pydantic document schemas separating raw provenance, extracted structured content, and verified relationships, and implements 100% offline extraction engines for judicial PDFs (`pdfplumber` / `pypdf`), India Code legislative HTML/PDFs, and scanned PDFs via Tesseract OCR fallback.

Requirements covered:
- **SCHEMA-01**: Canonical Pydantic models strictly separating raw document metadata, extracted structured content, and verified legal relationships.
- **SCHEMA-02**: Paragraph-level segmentation preserving original paragraph numbers, headings, sub-clauses, and verbatim quotations.
- **PARSE-01**: Digital PDF judgment extractor (`pdfplumber`) extracting text, coram, counsel, decision date, case numbers, and cited statutes.
- **PARSE-02**: Legislative parser extracting acts, sections, sub-sections, statements of objects, schedules, and amendment footnotes from India Code HTML/PDF sources.
- **OCR-01**: Automated offline Tesseract OCR fallback for scanned legal PDFs with English and Indian language routing.

</domain>

<decisions>
## Implementation Decisions

### 1. Canonical Document Schemas & Two-Tier URN Anchoring (`SCHEMA-01`, `SCHEMA-02`)
- **D3-01 (Three-Layer Schema Separation)**:
  - `RawSourceRef`: Anchors to Phase 1 `sha256`, `acquisition_id`, `canonical_urn`, and `source_tier`.
  - `ExtractedJudgment` / `ExtractedStatute`: Extracted structured content tagged with `extraction_method` (`DIGITAL_PDF`, `OCR_TESSERACT`, `HTML_DSPACE`), `extraction_confidence`, and `verification_status` (`UNVERIFIED` by default).
  - `VerifiedRelationshipRef`: Explicitly separated verified citation/treatment edges.
- **D3-02 (Paragraph & Statutory Fragment Anchors)**:
  - Every segmented paragraph (`ParagraphSegment`) and statutory clause (`SectionNode`, `SubSectionNode`) carries a Phase 1 two-tier URN fragment (`#p{num}`, `#s{sec}`, `#cl_{id}`) and preserves verbatim blockquotes (`quoted_blocks`).

### 2. Digital PDF & Legislative Extraction (`PARSE-01`, `PARSE-02`)
- **D3-03 (Verified Dependencies & Offline Execution)**:
  - Install and use `pdfplumber` and `pypdf` for digital PDF extraction.
  - All extraction modules live under `src/dharanex/parsers/` and operate 100% offline (verified by `verify_import_boundaries` and `enforce_air_gap`).

### 3. Offline Tesseract OCR Fallback (`OCR-01`)
- **D3-04 (Automatic Scanned PDF Detection)**:
  - Trigger OCR fallback automatically when digital text extraction yields `< 50` non-whitespace characters per page on average.
  - Auto-detect `tesseract.exe` on Windows (`PATH` or `C:\Program Files\Tesseract-OCR\tesseract.exe`), inspect available `--list-langs`, and gracefully fall back / warn when optional language packs (e.g. `hin.traineddata`) are not installed.

</decisions>
