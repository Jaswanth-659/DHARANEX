# Phase 3: Canonical Document Modeling & Extraction Engine - Research

**Researched:** 2026-12-02  
**Domain:** Canonical Legal Document Modeling, PDF/HTML Extraction, Offline Tesseract OCR on Windows 11  
**Confidence:** HIGH (Environment binaries & Python packages verified directly)

---

## 1. Verified Environment Findings

- **Python Runtime:** Python 3.11.9 on Windows 11.
- **Installed Libraries:** `Pillow (PIL)`, `beautifulsoup4`, `lxml`, `pytesseract` (0.3.13) are present; `pdfplumber` and `pypdf` need installation for Phase 3 (`pip install pdfplumber pypdf`).
- **Tesseract OCR Binary:** Verified present at `C:\Program Files\Tesseract-OCR\tesseract.exe` (not on default `PATH`, so `TesseractOcrEngine` must check both `shutil.which("tesseract")` and standard Windows install paths).
- **Available Tessdata Languages:** `eng`, `osd` (verified via `tesseract.exe --list-langs`). `hin` is not currently installed in `C:\Program Files\Tesseract-OCR/tessdata/`, so language routing must inspect available languages at runtime and gracefully fall back to `eng` with a structured warning if a requested regional language pack is absent.

---

## 2. Extraction Architecture

1. **Canonical Models (`src/dharanex/schemas/documents.py`):**
   - Strictly separate `RawSourceRef`, `ExtractedJudgment`, `ExtractedStatute`, and `VerifiedRelationshipRef`.
   - `ParagraphSegment`: `paragraph_number`, `fragment_id` (`#p1`), `heading`, `text`, `quoted_blocks`, `cited_references`.
   - `StatuteSection` / `StatuteSchedule` / `AmendmentFootnote`: Structured statutory tree with `#s{num}` and `#cl_{id}` fragments.
2. **Segmentation Engine (`src/dharanex/parsers/segmenter.py`):**
   - Deterministic regex + indentation/line-break segmentation preserving numbered Indian judgment paragraphs (`1.`, `[1]`, `12.`), section headings, and indented/quoted blocks.
3. **Digital PDF Judgment Extractor (`src/dharanex/parsers/pdf_judgment.py`):**
   - Subclasses `BaseParser` (`dharanex.parsers.base`).
   - Uses `pdfplumber` (with `pypdf` fallback) to extract page text, calculates avg non-whitespace chars/page, and triggers `OcrEngine` if `< 50` chars/page.
   - Extracts metadata: coram (judges), counsel, decision date, case numbers, neutral citations (via Phase 1 `normalize_citation`), and statutory references.
4. **India Code Legislative Parser (`src/dharanex/parsers/indiacode_statute.py`):**
   - Subclasses `BaseParser`.
   - Parses India Code HTML (and extracted PDF text) to extract Act title, Act number/year, Statement of Objects and Reasons, Sections, Sub-sections, Schedules, and `[Subs. by Act ...]` / `[Ins. by Act ...]` amendment footnotes.
5. **Offline OCR Fallback Engine (`src/dharanex/parsers/ocr.py`):**
   - Uses `Pillow` + `pytesseract` / subprocess `tesseract.exe` with `eng` + optional Indian language routing (`hin`, etc.) and image preprocessing (grayscale + contrast/thresholding via `PIL.ImageOps` / `ImageFilter` to stay lightweight within 16 GB RAM).
