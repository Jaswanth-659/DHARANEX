# Authentic Legal Corpus Staging Directory (Option A — Manual Import)

Place authentic, appropriately licensed primary Indian legal documents here for offline `MANUAL_IMPORT` acceptance verification (`SLICE-01` & `SLICE-02`):

- **Supreme Court Judgment (`SLICE-01`):** `sci_judgment.pdf` (downloaded from `https://scr.sci.gov.in/` or `https://www.sci.gov.in/`)
- **Central Act (`SLICE-02`):** `A1996-26.pdf` (The Arbitration and Conciliation Act, 1996, downloaded from `https://www.indiacode.nic.in/handle/123456789/1978`)

Both files are ingested via `AcquisitionPipeline` with `collection_method="MANUAL_IMPORT"`, SHA-256 deduplication, and `OGDL_INDIA` provenance.
