# Feature Research

**Domain:** Local-First Indian Legal Intelligence Infrastructure  
**Researched:** 2026-11-18  
**Confidence:** HIGH  

## Feature Landscape

### Table Stakes (Users Expect These)

Features legal researchers, advocates, and judicial scholars assume exist. Missing these makes the system unreliable.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| **Cryptographic Integrity & Raw Document Preservation** | Legal research requires tamper-evident audit trails. A researcher must trace any citation back to an immutable original document. | MEDIUM | Preserves raw PDF/HTML in a local vault with SHA-256 verification and immutable acquisition metadata. |
| **Canonical Indian Legal Document Schemas** | Indian judgments and statutes have specific structures (Court, Bench, Coram, Neutral Citation, CNR, Case Number, Parties, Acts cited). | MEDIUM | Strict Pydantic models separating document metadata, extracted paragraphs, and verified relationships. |
| **Point-in-Time Temporal Legislation Tracking** | Laws change constantly via amendments, substitutions, insertions, and repeals. Lawyers must know what the law stated on the exact date of an incident. | HIGH | Models legislative version trees, assent dates, official gazette notification dates, and prospective/retrospective applicability. |
| **Nationwide Legal Source Registry** | Indian law spans the Union, 28 States, 8 UTs, 25 High Courts with benches, district courts, and tribunals. Coverage must be cataloged uniformly. | HIGH | Jurisdiction-independent registry with uniform metadata schemas, status tracking, and gap identification. |
| **Paragraph-Level Text & Citation Extraction** | Headnotes are insufficient; Indian courts cite specific paragraphs and statutory sub-sections. | MEDIUM | Clean paragraph segmentation preserving numbering, quotation blocks, and statutory references. |
| **Offline Lexical Search (BM25)** | Fast, responsive full-text querying across acts, sections, and judgments without internet connectivity. | LOW | SQLite FTS5 implementation with ranking on title, section text, and headnotes. |
| **Coverage Gap Transparency** | When an official portal is blocked, rate-limited, or offline, the system must not falsely claim comprehensive coverage or return empty results. | LOW | Explicit recording of inaccessible sources as `COVERAGE_GAP` records in the registry. |

### Differentiators (Competitive Advantage)

Features that set DHARANEX apart from conventional commercial legal databases and generic AI wrappers.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| **Three-Layer Deterministic/Symbolic Intelligence** | Prevents AI hallucinations by resolving statutory versions, court hierarchies, and citation graphs deterministically before LLM synthesis. | HIGH | Knowledge graph traversal + hybrid retrieval; LLM is strictly an explainer/synthesizer, never the source of legal truth. |
| **Rigorous Distinction: Integrity vs Authenticity vs Precedent** | File checksums prove file preservation; official digital signatures prove authenticity; judicial treatment analysis proves precedential validity. | MEDIUM | Dedicated status fields in document records preventing false claims of authority. |
| **Strict Air-Gapped Local Privacy** | Advocates and corporate legal teams handle highly confidential client briefs, contracts, and case strategies. Zero cloud leakage guarantees compliance with advocate-client privilege. | MEDIUM | Hard separation of online acquisition engine from offline processing, storage, embedding, and inference. |
| **Private Case Workspace Isolation** | Case facts, evidence, and client chronologies (Phase 4) must remain strictly partitioned from the public legal knowledge graph. | MEDIUM | SQLite database multi-schema or isolated database files per private case matter. |
| **Hardware-Optimized Local Inference** | Runs efficiently on standard consumer hardware (Windows 11, 16 GB RAM, 2 GB VRAM MX450) without requiring data center GPUs. | HIGH | Quantized 1.5B–3B GGUF models running CPU-first with strict memory caps. |

### Anti-Features (Commonly Requested, Often Problematic)

Features that appear attractive on the surface but compromise legal accuracy, system stability, or data sovereignty.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| **Unrestricted Mass Web Scraping in Phase 1** | Desire to claim "all 28 states downloaded immediately". | Results in corrupt datasets, IP bans, CAPTCHA blocks, unverified metadata, and pipeline crashes. | Build and verify the adapter framework on representative vertical slices (Supreme Court + India Code) first. |
| **Cloud LLM API Integration (OpenAI/Anthropic)** | Quicker to set up than local GGUF models. | Violates local-first mandate, compromises legal confidentiality, leaks client queries, and prevents offline utility. | Local quantized GGUF inference via llama.cpp on CPU. |
| **Generative LLM as Source of Legal Truth** | Simple chatbot interface that drafts legal summaries directly from prompt memory. | Severe risk of hallucinated citations, non-existent sections, and outdated repealed laws. | Deterministic citation resolution + hybrid retrieval grounding; LLM only formats verified retrieved authorities. |
| **Treating Cited Cases Automatically as Approved Precedent** | Automated graph linking assumption that every citation is favorable. | In Indian jurisprudence, citations often distinguish, question, explain, or overrule earlier rulings. | Explicit judicial treatment modeling (`OVERRULED`, `DISTINGUISHED`, `AFFIRMED`, `CITED`). |
| **Commercial Aggregator API Reliance** | Quick access to bulk judgments. | Third-party commercial APIs are non-authoritative, brittle, and create vendor lock-in. | Official primary government sources as authoritative truth; third-party datasets strictly as discovery aids. |

---

## Feature Dependencies

```
[National Source Registry & Adapter Architecture]
    │
    └──requires──> [Controlled Acquisition Client (HTTPX)]
                       │
                       └──requires──> [Local File Vault & SHA-256 Checksums]
                                          │
                                          └──requires──> [Canonical Pydantic Schemas & Normalization]
                                                             │
                                                             ├──requires──> [SQLite Relational Metadata & FTS5 Index]
                                                             │                  │
                                                             │                  └──requires──> [Deterministic Citation & Graph Engine]
                                                             │                                     │
                                                             │                                     └──requires──> [Hybrid Retrieval (BM25 + Semantic)]
                                                             │                                                        │
                                                             │                                                        └──requires──> [Local LLM Grounded Inference]
                                                             │
                                                             └──requires──> [Temporal Statutory Versioning Engine]
```

### Dependency Notes

- **Deterministic Citation & Graph Engine requires Canonical Schemas:** Without standard entity IDs and paragraph-level segmentation, citations cannot resolve reliably.
- **Hybrid Retrieval requires Deterministic Graph + FTS5:** Lexical BM25 search and graph filters narrow candidates before embedding distance or LLM synthesis is applied.
- **Local LLM Grounded Inference requires Hybrid Retrieval:** The LLM receives strictly verified primary text passages in its prompt context window.
