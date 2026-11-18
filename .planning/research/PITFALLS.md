# Pitfalls Research

**Domain:** Local-First Indian Legal Intelligence Infrastructure  
**Researched:** 2026-11-18  
**Confidence:** HIGH  

## Critical Pitfalls

### Pitfall 1: Confusing File Checksum Integrity with Official Legal Authenticity

**What goes wrong:**  
A developer computes a SHA-256 hash of a downloaded judgment PDF, stores it in the database, and reports the document as "Verified and Authoritative." Users assume the text represents official certified court record, when in fact the file was sourced from an unverified mirror, an unofficial draft, or an unnotified bill.

**Why it happens:**  
Conflation of cryptographic data integrity (the file has not been altered since download) with legal provenance and authenticity (the file was issued by a designated judicial authority).

**How to avoid:**  
Implement explicit three-stage status tracking in the schema:
1. `integrity_verified`: Boolean confirming SHA-256 matches the stored vault artifact.
2. `provenance_tier`: Categorized as `OFFICIAL_PRIMARY` (e.g., e-SCR, High Court portal, India Code, Gazette), `VERIFIED_PUBLIC_ARCHIVE`, or `SECONDARY_DISCOVERY`.
3. `authenticity_status`: Distinct from file hash; records digital signature verification where available or official publication reference.

**Warning signs:**  
Code reviews showing `is_verified = True` solely derived from `hashlib.sha256(data).hexdigest()`.

**Phase to address:**  
Phase 1 (Foundational Data Architecture & Provenance).

---

### Pitfall 2: Treating Citations as Automatic Favorable Precedents

**What goes wrong:**  
The knowledge graph automatically links Case A to Case B via an edge labeled `CITES`, and downstream intelligence or search algorithms assume Case B supports Case A's proposition. In reality, Case A explicitly distinguished, criticized, or overruled Case B.

**Why it happens:**  
Generic NLP citation extractors detect case names or citations without classifying the judicial treatment context (e.g., "we respectfully disagree with the view taken in...", "the ruling in X is per incuriam", "X has been superseded by the 2019 amendment").

**How to avoid:**  
Model citation graph edges with explicit treatment types:
- `CITES_NEUTRAL`: Mentioned or referenced without substantive adoption or rejection.
- `AFFIRMED_FOLLOWED`: Applied and approved.
- `DISTINGUISHED`: Held inapplicable on facts or law.
- `DOUBTED_CRITICIZED`: Questioned or limited in scope.
- `OVERRULED`: Explicitly overturned by a larger bench or constitutional bench.

**Warning signs:**  
Graph schemas that define only `(Case)-[:CITES]->(Case)` without edge attributes for treatment, bench strength, or subsequent overruling history.

**Phase to address:**  
Phase 1 (Graph Edge Schema) & Phase 2 (Judicial Treatment Analysis).

---

### Pitfall 3: Assuming India Code is Comprehensive for All Indian Law

**What goes wrong:**  
A platform indexes `indiacode.nic.in` and claims complete coverage of Indian legislation. However, state-level legislation (enacted by the 28 State Legislative Assemblies), subordinate legislation (rules, regulations, municipal bye-laws), and state amendments to concurrent central acts (e.g., Code of Civil Procedure, Code of Criminal Procedure, Land Acquisition Act) are frequently missing, delayed, or unintegrated on central portals.

**Why it happens:**  
Assuming India is a unitary legal system rather than a federal union with extensive concurrent and state legislative powers under the Seventh Schedule of the Constitution.

**How to avoid:**  
1. Architect the National Legal Source Registry to explicitly track all 28 States and 8 UTs as distinct jurisdictions.
2. Maintain separate registries for Central Acts, State Acts, State Amendments to Central Acts, and Official State Gazettes.
3. Record missing or delayed state sources as explicit `COVERAGE_GAP` records rather than silent omissions.

**Warning signs:**  
Queries on state laws returning empty results without indicating that the state legislative registry has not yet been onboarded.

**Phase to address:**  
Phase 1 (National Legal Source Registry & Extensible Adapters).

---

### Pitfall 4: Temporal Statutory Blindness

**What goes wrong:**  
An advocate is researching an offence committed on 15 June 2018 under the Prevention of Corruption Act or Companies Act. The system searches the act as amended in 2023, presenting definitions, penalties, and procedural mandates that did not exist on the date of the incident. This produces legally defective advice and invalid court submissions.

**Why it happens:**  
Databases store only the "latest consolidated text" of a statute, overwriting historical revisions.

**How to avoid:**  
1. Implement point-in-time statutory versioning where each section has an effective date range (`valid_from`, `valid_to`, `assent_date`, `gazette_notification_date`).
2. Model amendments as discrete transactions linked to specific Amending Acts.
3. Support temporal queries: `get_section_at_date("Companies Act, 2013", section="135", date="2018-06-15")`.

**Warning signs:**  
Statute database tables having only a single `content` column without version trees, amendment references, or temporal validity ranges.

**Phase to address:**  
Phase 1 (Temporal Legislation & Amendment Engine).

---

### Pitfall 5: Memory Exhaustion & System Freezes on 16 GB RAM / 2 GB VRAM

**What goes wrong:**  
Attempting to load standard 7B/8B parameter LLMs (like Llama-3-8B or Mistral-7B) or running PyTorch GPU tensors on an NVIDIA GeForce MX450 (which has only 2 GB dedicated GDDR5/GDDR6 VRAM). The process triggers CUDA out-of-memory errors, crashes, or forces Windows 11 into heavy virtual memory paging, grinding the system to a halt.

**Why it happens:**  
Underestimating the memory footprint of modern generative models and ignoring local hardware constraints.

**How to avoid:**  
1. Enforce CPU-first inference using `llama.cpp` / `llama-cpp-python` with AVX2 optimizations.
2. Restrict LLM evaluations to small, high-density quantized models (1.5B–3B parameter class, e.g., Qwen-2.5-1.5B/3B, Llama-3.2-1B/3B GGUF Q4_K_M).
3. Use ONNX Runtime for multilingual embeddings (memory footprint < 150 MB).
4. Run SQLite with streaming cursor iterations (`fetchall()` avoided on large result sets).
5. Add automated memory benchmark assertions to the test suite.

**Warning signs:**  
Importing full `transformers` or attempting `device="cuda"` initialization on the MX450 without checking available VRAM.

**Phase to address:**  
Phase 1 (Storage streaming) & Phase 2 (Local LLM Inference Engine).

---

### Pitfall 6: Silently Dropping Inaccessible Sources or Assuming Negative Truth

**What goes wrong:**  
When an official government portal (e.g., a High Court judgment search or state gazette server) responds with an HTTP 403, 503, CAPTCHA challenge, or connection timeout, the scraper treats the response as "zero cases found" or quietly drops the job. Downstream search queries falsely conclude that no judgments exist on the topic.

**Why it happens:**  
Catching general exceptions in scraping routines and returning empty lists `[]` rather than propagating and recording coverage failures.

**How to avoid:**  
1. All acquisition failures must produce structured `AcquisitionFailure` / `CoverageGap` records with HTTP status, URL, error message, and timestamp.
2. The National Source Registry must expose a queryable gap metric: e.g., `coverage_status: DEGRADED / INACCESSIBLE`.
3. In user queries, if a relevant court's data is incomplete or unavailable, display a prominent disclaimer: *"Warning: Coverage for [Court Name] for [Years] is currently incomplete due to portal access restrictions."*

**Warning signs:**  
Collector code containing `except Exception: return []`.

**Phase to address:**  
Phase 1 (Collector Framework & Error Classification).

---

### Pitfall 7: Network Leakage During Local Processing & Inference

**What goes wrong:**  
While the system is intended to be local-first and air-gapped, standard third-party libraries (e.g., huggingface hub, telemetry in analytics packages, automated version checkers, or PDF renderers) make spontaneous background HTTP calls to download weights, check updates, or send anonymous usage metrics. This leaks metadata and violates client confidentiality.

**Why it happens:**  
Default configurations of modern ML and web frameworks often include telemetry or online model loading by default.

**How to avoid:**  
1. Hard-enforce offline execution flags: set `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `DO_NOT_TRACK=1` in environment initialization.
2. The network client (`httpx`) must be strictly quarantined within the `collectors/` module; no other package or module in `dharanex` may import networking libraries or open sockets.
3. Include an automated air-gap verification test using socket interception that asserts zero network socket creation when running extraction, graph querying, and inference.

**Warning signs:**  
Network activity detected during document parsing, embedding generation, or test runs.

**Phase to address:**  
Phase 1 (Core Architecture & Automated Offline Gate Tests).
