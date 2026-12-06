# DHARANEX — National Legal & Regulatory Acquisition Engine (NLAE) Architecture Specification

**Status:** Permanent Product Specification (Scheduled for Phase 8; does not expand Phase 6)  
**Updated:** 2026-12-06  

---

## 1. Complete Legal-Domain Taxonomy

Every ingested record in DHARANEX is classified within one unified repository using a controlled hierarchical `LegalDomain` taxonomy + `AuthorityBindingLevel` (distinguishing binding primary law from administrative directions, advisory guidance, and explanatory material):

| Top-Level Domain | Sub-Domains / Coverage |
|---|---|
| `CONSTITUTIONAL` | Constitution of India, Constitutional Amendments, Schedules, Constituent Assembly Debates |
| `CRIMINAL` | BNS / IPC, BNSS / CrPC, BSA / Evidence Act, Special Penal Statutes |
| `CIVIL_PROCEDURE` | CPC, Limitation, Specific Relief, Arbitration & Conciliation |
| `CONTRACT_COMMERCIAL` | Indian Contract Act, Sale of Goods, Partnership, Commercial Courts |
| `PROPERTY_LAND_REGISTRATION` | Transfer of Property, Registration, Stamp Acts, State Land Revenue & Tenancy |
| `FAMILY_SUCCESSION` | Hindu, Muslim, Christian, Parsi, Special Marriage, Guardianship, Succession |
| `LABOUR_EMPLOYMENT` | Labour Codes, Industrial Disputes, EPF, ESI, Minimum Wages, Shops & Establishments |
| `TAXATION_CUSTOMS` | Income Tax, CGST/SGST/IGST, Customs, Excise, State Duties |
| `CONSUMER_PROTECTION` | Consumer Protection Act, CCPA Notifications, NCDRC/SCDRC/DCDRC Decisions |
| `CYBER_IT_DATA` | Information Technology Act, DPDP Act, CERT-In Directions, Intermediary Rules |
| `CORPORATE_INSOLVENCY` | Companies Act, IBC, NCLT/NCLAT Decisions, MCA Circulars |
| `BANKING_FINANCE` | RBI Master Directions, SEBI Regulations, FEMA, SARFAESI, NI Act |
| `INTELLECTUAL_PROPERTY` | Patents, Trademarks, Copyright, Designs, GI, IPD Decisions |
| `ENVIRONMENTAL` | EPA, Water/Air/Forest/Wildlife Acts, NGT Decisions, CPCB/SPCB Notifications |
| `EDUCATION_UNIVERSITY` | UGC, AICTE, State University Acts, Admission & Regulatory Guidelines |
| `HEALTHCARE_PHARMA` | Drugs & Cosmetics, NMC, Clinical Establishments, FSSAI |
| `MUNICIPAL_LOCAL_GOV` | Municipal Corporation Acts, Panchayati Raj, Building Bye-Laws |
| `AGRICULTURE_REVENUE` | APMC, Essential Commodities, Irrigation, State Land-Revenue Codes |
| `INFRA_TELECOM_ENERGY` | Electricity Act, CERC/SERC Orders, TRAI Regulations, Telecom Act |
| `IMMIGRATION_CITIZENSHIP` | Citizenship Act, Passports, Foreigners Act, Visa/OCI Rules |
| `PUBLIC_ADMIN_RTI` | RTI Act, CIC/SIC Orders, Administrative Tribunals, Service Rules |
| `PROFESSIONAL_REGULATION` | Advocates Act (BCI), ICAI, ICSI, Medical/Engineering Council Disciplinary Rules |
| **`TRAFFIC_TRANSPORT_ROAD_SAFETY`** *(Mandatory)* | Motor Vehicles Act (Central & State amendments), CMVR, State MV Rules, Traffic Offences, Fine & Penalty Schedules, State Compounding Fees, E-Challan & Dispute/Appeal Procedures, Driving Licence, Registration & Road Tax, Permits/Fitness/Insurance, Parking & Road-Use Rules, Road Safety Guidelines, Transport Court/Tribunal Decisions |
| `PRACTICAL_GUIDANCE` | Government Circulars, Department Notifications, Procedural Manuals, Prescribed Forms, Regulatory FAQs, Legal-Aid Info, Grievance Procedures, Official Policy Reports |

**Authority Binding Classification (`AuthorityBindingLevel`):**
- `BINDING_PRIMARY_LEGISLATION` (Constitution, Acts, Ordinances)
- `BINDING_SUBORDINATE_LEGISLATION` (Rules, Regulations, Statutory Notifications, Orders)
- `BINDING_JUDICIAL_PRECEDENT` (Court & Tribunal Judgments/Orders)
- `ADMINISTRATIVE_DIRECTION` (Circulars, Office Memoranda, Master Directions)
- `ADVISORY_GUIDANCE` (Official FAQs, Manuals, Guidelines, Policy Reports)

---

## 2. Nationwide Official-Source Registry Design

Extends `src/dharanex/registry/models.py` (`legal_sources`) across:
- **Courts & Tribunals:** Supreme Court (`scr.sci.gov.in`, `www.sci.gov.in`), all 25 High Courts + benches, District Courts (`judgments.ecourts.gov.in`), NCLT/NCLAT, NGT, ITAT, CESTAT, CAT, SAT, NCDRC, CIC, CERC/TRAI/TDSAT.
- **Legislative & Gazette Portals:** India Code (`indiacode.nic.in`), e-Gazette of India (`egazette.gov.in`), 28 State & 8 UT Gazette / Legislative portals.
- **Transport & Traffic Authorities (Mandatory):** Ministry of Road Transport & Highways (`morth.nic.in`), Parivahan/Vahan/Sarathi/e-Challan official portals (`parivahan.gov.in`, `echallan.parivahan.gov.in`), State Transport Department notification portals across 28 States & 8 UTs.
- **Sectoral Regulators & Ministries:** RBI, SEBI, MCA, CBIC/GST Council, MeitY, MoEFCC, UGC, FSSAI, NALSA.

Each `LegalSource` tracks: `jurisdiction_code`, `domain`, `source_category`, `document_types`, `date_range_covered`, `languages`, `acquisition_status`, `completeness_estimate`, and `access_restrictions`.

---

## 3. Acquisition Feasibility Report (Verified vs. Unverified)

| Portal / Source | Verified Status (Observed) | Access Constraints & Policy |
|---|---|---|
| `https://www.sci.gov.in/` | `HTTP 200` on homepage; `/view-pdf/` uses JS/session viewer | Automated bulk scraping of `/view-pdf/` not directly static; `s3waas` static PDFs accessible where linked. |
| `https://scr.sci.gov.in/` | `CAPTCHA_GATED` (verified in Phase 6 probe) | Requires human-in-the-loop CAPTCHA resolution before session resume; never bypassed automatically. |
| `https://www.indiacode.nic.in/` | DSpace `/handle/` & `/bitstream/` structure verified; live probe timed out | `PORTAL_UNSTABLE` / slow response; requires polite retry/backoff + longer read timeouts + incremental checkpointing. |
| `https://judgments.ecourts.gov.in/` | `CAPTCHA_GATED` | Requires interactive CAPTCHA; recorded as `COVERAGE_GAP` until human-assisted session acquisition. |
| State Gazettes, Transport/MoRTH, Regulators | `UNPROBED_ENDPOINT` / `UNVERIFIED` | Must be probed individually before claiming live automated coverage; inaccessible portals recorded as `COVERAGE_GAP`. |

**Strict Privacy & Authorization Guardrail:** DHARANEX acquires *only* public legal/regulatory/penalty-schedule documents. It never bulk-collects private citizen records, personal vehicle/e-challan records, or unauthorized restricted databases.

---

## 4. Automated Acquisition Architecture

End-to-end automated pipeline (user initiates acquisition and only intervenes for genuine human-only gates):
1. **Source Discovery & Scheduler:** Reads active `LegalSource` entries (skipping `SCRAPE_PROHIBITED` / unauthorized targets).
2. **Document Discovery:** Adapter (`BaseCollector` subclass) enumerates new/updated document URLs or metadata pages.
3. **Polite Fetch:** `PoliteHttpClient` enforces per-host rate limits, exponential backoff, ETag/If-Modified-Since checks.
4. **Vault & SHA-256 Deduplication:** `VaultManager` computes SHA-256; identical bytes reuse existing `content_objects` while preserving distinct 1:N `acquisition_records` (`collection_method="AUTOMATED"` vs `"MANUAL_IMPORT"`).
5. **Classification & Jurisdiction Tagging:** Maps `LegalDomain`, `AuthorityBindingLevel`, `jurisdiction_code`, and `effective_from`/`effective_to`.
6. **Offline Extraction & OCR:** `PdfJudgmentExtractor`, `IndiaCodeStatuteParser`, `TesseractOcrEngine`, and domain-specific extractors (e.g. `TrafficPenaltyExtractor`).
7. **Indexing & Knowledge Graph:** Updates `fts_documents` (FTS5), `graph_nodes`, `graph_edges`, `edge_evidence`, `statutory_versions`, and `coverage_metrics`.
8. **Retry & Resume:** Persistent `acquisition_jobs` / `acquisition_checkpoints` table allows interrupted runs to resume without re-downloading completed items.

---

## 5. CAPTCHA-Assisted Resume Architecture

When an automated collector encounters `SourceAccessRestrictedError` (`CAPTCHA_GATED` or `AUTH_REQUIRED`):
1. **Pause & Checkpoint:** Job transitions to `PAUSED_HUMAN_REQUIRED` in SQLite (`acquisition_jobs`), preserving cursor/URL state and recording a `CoverageGapRecord`.
2. **User Notification:** Surfaces the exact portal URL and reason in the UI/CLI.
3. **Human Verification:** The user completes the CAPTCHA or login directly in a visible browser session (never solved or bypassed programmatically).
4. **Artifact / Session Handoff & Auto-Resume:** Once the user confirms completion (or provides the downloaded/session-authorized artifacts), the job automatically resumes from its saved checkpoint through the exact same canonical vault, provenance, extraction, and graph pipeline.

---

## 6. Unified Repository Data Model

One unified SQLite (`dharanex.db`) + Content-Addressed Vault (`data/vault/`):
- **Shared Core Tables:** `content_objects`, `acquisition_records`, `decisions`, `citation_aliases`, `legislative_events`, `statutory_versions`, `amendment_operations`, `graph_nodes`, `graph_edges`, `edge_evidence`, `fts_documents`.
- **Domain & Binding Extensions (Phase 8):**
  - `document_classifications` (`entity_urn`, `domain`, `sub_domain`, `binding_level`, `jurisdiction_code`, `applicability_status`).
  - **Time-Aware & Jurisdiction-Aware Penalty Schedule (`traffic_penalties`):**
    - `id`, `offence_code`, `offence_description`, `statutory_provision_urn` (e.g. MV Act s. 184), `jurisdiction_code` (Central or State/UT), `state_notification_ref`, `base_statutory_penalty`, `compounding_amount`, `penalty_authority_type` (`COURT_IMPOSED` vs `STATE_COMPOUNDING`), `repeat_offence_conditions`, `effective_from`, `effective_to`, `source_sha256`, `verification_status`.
    - Never presents an expired fine as current; distinguishes court-imposed penalties from state-notified compounding fees.

---

## 7. Temporal Legal Applicability Model

Every legal instrument/provision carries an explicit `ApplicabilityStatus`:
- `CURRENTLY_APPLICABLE`
- `HISTORICAL_SUPERSEDED`
- `REPEALED`
- `AMENDED`
- `NOT_YET_COMMENCED`
- `SUPERSEDED_RULE_OR_NOTIFICATION`
- `PENDING_OR_UNCERTAIN`

Combined with Phase 4's `TemporalResolver` and Phase 7's `Main Legal Archive` vs `Historical / Old-Law Archive` views (`HIST-01`, `HIST-02`), historical versions are never overwritten when newer versions arrive.

---

## 8. Incremental Update Architecture

- **Conditional HTTP Fetch:** Stores `http_etag`, `http_last_modified`, and `content_sha256` per `source_url`.
- **Change Detection:** If server returns `304 Not Modified` or identical SHA-256, only `acquisition_records` / `last_verified_at` updates (zero duplicate vault files). If bytes change, a new `content_objects` entry and new `statutory_versions` / `traffic_penalties` version is created while closing the prior version's `effective_to` date.

---

## 9. Coverage and Completeness Measurement

Tracks `coverage_snapshots` across `(jurisdiction_code, domain, source_category, document_type, language)`:
- `verified_acquired_count` (actually in vault + verified SHA-256)
- `estimated_total_count` (when known from official index)
- `inaccessible_gap_count` (`COVERAGE_GAP`)
- `date_range_min` / `date_range_max`
- Explicitly separates **verified coverage** from **estimated** or **inaccessible** coverage — never representing missing data as an empty corpus.

---

## 10. Phased Implementation Plan

- **Phase 6 (Current — Unchanged):** `SLICE-01`, `SLICE-02`, `BKUP-01`.
- **Phase 7 (Approved Next):** `GRAPH-03`, `API-01`, `UI-01`, `UI-02`, `HIST-01`, `HIST-02`.
- **Phase 8 (New — NLAE Expansion):**
  - `08-01`: Unified Domain Taxonomy, Binding-Authority Models, Applicability Enums & `traffic_penalties` Schema (`NLAE-01`, `NLAE-02`).
  - `08-02`: Automated Incremental Job Runner, Checkpointing & CAPTCHA-Assisted Pause/Resume State Machine (`NLAE-03`, `NLAE-04`).
  - `08-03`: Coverage & Completeness Telemetry + Jurisdiction/Transport/Regulator Adapters (`NLAE-05`, `NLAE-06`).
