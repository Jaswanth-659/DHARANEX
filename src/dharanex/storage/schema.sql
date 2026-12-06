-- DHARANEX Canonical Relational Schema
-- SQLite WAL mode authority per D-13

PRAGMA foreign_keys = ON;

-- 1. Physical Content Objects (deduplicated by SHA-256) per D-05
CREATE TABLE IF NOT EXISTS content_objects (
    sha256 TEXT PRIMARY KEY,
    file_size_bytes INTEGER NOT NULL,
    mime_type TEXT NOT NULL,
    vault_relative_path TEXT NOT NULL,
    integrity_verified_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- 2. Acquisition Provenance Records per D-05, D-06, and D-14
CREATE TABLE IF NOT EXISTS acquisition_records (
    id TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL,
    source_url TEXT NOT NULL,
    acquisition_timestamp TEXT NOT NULL,
    collector_name TEXT NOT NULL,
    collector_version TEXT NOT NULL,
    collection_method TEXT NOT NULL,
    source_tier TEXT NOT NULL,
    http_status INTEGER,
    http_etag TEXT,
    http_last_modified TEXT,
    license_type TEXT NOT NULL,
    license_terms_url TEXT,
    signature_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
    signature_evidence TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (sha256) REFERENCES content_objects(sha256)
);

-- 3. Judicial Decisions Container per D-01 and D-11
CREATE TABLE IF NOT EXISTS decisions (
    id TEXT PRIMARY KEY,
    canonical_urn TEXT UNIQUE NOT NULL,
    court TEXT NOT NULL,
    doc_type TEXT NOT NULL,
    year INTEGER NOT NULL,
    case_slug TEXT NOT NULL,
    decision_date TEXT NOT NULL,
    decision_type TEXT NOT NULL,
    ordinal INTEGER NOT NULL DEFAULT 1,
    sha256 TEXT,
    authority_status TEXT NOT NULL DEFAULT 'UNASSESSED',
    created_at TEXT NOT NULL,
    FOREIGN KEY (sha256) REFERENCES content_objects(sha256)
);

-- 4. Scoped Citation Aliases Table per D-02
CREATE TABLE IF NOT EXISTS citation_aliases (
    id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    citation_type TEXT NOT NULL,
    citation_raw TEXT NOT NULL,
    citation_normalized TEXT NOT NULL,
    is_primary_external_id INTEGER NOT NULL DEFAULT 0,
    source_attribution TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (decision_id) REFERENCES decisions(id) ON DELETE CASCADE,
    UNIQUE (jurisdiction, citation_type, citation_normalized, decision_id)
);

-- 5. Evidence-Backed Judicial Treatments per D-12
CREATE TABLE IF NOT EXISTS judicial_treatments (
    id TEXT PRIMARY KEY,
    source_decision_id TEXT NOT NULL,
    target_decision_id TEXT NOT NULL,
    treatment_type TEXT NOT NULL,
    source_paragraphs TEXT,
    treatment_date TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (source_decision_id) REFERENCES decisions(id),
    FOREIGN KEY (target_decision_id) REFERENCES decisions(id)
);

-- 6. Quarantine Queue for Ambiguous / Colliding Records per D-04
CREATE TABLE IF NOT EXISTS quarantine_records (
    id TEXT PRIMARY KEY,
    raw_input TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    detected_conflict TEXT,
    created_at TEXT NOT NULL
);

-- 7. Immutable Audit Logs per D-07
CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    target_path TEXT NOT NULL,
    status TEXT NOT NULL,
    details TEXT,
    timestamp TEXT NOT NULL
);

-- Indexes for high-performance lookup
CREATE INDEX IF NOT EXISTS idx_acquisition_sha256 ON acquisition_records(sha256);
CREATE INDEX IF NOT EXISTS idx_decisions_urn ON decisions(canonical_urn);
CREATE INDEX IF NOT EXISTS idx_decisions_sha256 ON decisions(sha256);
CREATE INDEX IF NOT EXISTS idx_citation_aliases_lookup ON citation_aliases(jurisdiction, citation_normalized);
CREATE INDEX IF NOT EXISTS idx_citation_aliases_decision ON citation_aliases(decision_id);
CREATE INDEX IF NOT EXISTS idx_treatments_target ON judicial_treatments(target_decision_id);
CREATE INDEX IF NOT EXISTS idx_treatments_source ON judicial_treatments(source_decision_id);

-- 8. National Legal Source Registry per REG-01, REG-02
CREATE TABLE IF NOT EXISTS legal_sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    jurisdiction_code TEXT NOT NULL,
    jurisdiction_name TEXT NOT NULL,
    jurisdiction_level TEXT NOT NULL,
    category TEXT NOT NULL,
    parent_court TEXT,
    bench_name TEXT,
    base_url TEXT,
    source_tier TEXT NOT NULL DEFAULT 'OFFICIAL_PRIMARY',
    access_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
    notes TEXT,
    created_at TEXT NOT NULL
);

-- 9. Explicit Coverage Gaps Registry per REG-03
CREATE TABLE IF NOT EXISTS coverage_gaps (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    jurisdiction_code TEXT NOT NULL,
    reason TEXT NOT NULL,
    details TEXT,
    detected_at TEXT NOT NULL,
    FOREIGN KEY (source_id) REFERENCES legal_sources(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_legal_sources_jurisdiction ON legal_sources(jurisdiction_code);
CREATE INDEX IF NOT EXISTS idx_legal_sources_category ON legal_sources(category);
CREATE INDEX IF NOT EXISTS idx_coverage_gaps_source ON coverage_gaps(source_id);
CREATE INDEX IF NOT EXISTS idx_coverage_gaps_jurisdiction ON coverage_gaps(jurisdiction_code);


-- 10. Legislative Milestone Events per TEMP-02
CREATE TABLE IF NOT EXISTS legislative_events (
    id TEXT PRIMARY KEY,
    act_urn TEXT NOT NULL,
    assent_date TEXT,
    gazette_date TEXT,
    enforcement_date TEXT,
    gazette_notification_ref TEXT,
    notes TEXT,
    created_at TEXT NOT NULL
);

-- 11. Point-in-Time Statutory Versions per TEMP-01
CREATE TABLE IF NOT EXISTS statutory_versions (
    id TEXT PRIMARY KEY,
    section_urn TEXT NOT NULL,
    act_urn TEXT NOT NULL,
    version_number INTEGER NOT NULL,
    valid_from TEXT NOT NULL,
    valid_to TEXT,
    status TEXT NOT NULL DEFAULT 'IN_FORCE',
    text TEXT NOT NULL,
    legislative_event_id TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (section_urn, version_number)
);

-- 12. Discrete Amendment Operations per TEMP-03
CREATE TABLE IF NOT EXISTS amendment_operations (
    id TEXT PRIMARY KEY,
    target_section_urn TEXT NOT NULL,
    amending_act_urn TEXT NOT NULL,
    amending_section_ref TEXT,
    operation_type TEXT NOT NULL,
    effective_date TEXT NOT NULL,
    is_retrospective INTEGER NOT NULL DEFAULT 0,
    saving_clause_text TEXT,
    resulting_text TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_leg_events_act ON legislative_events(act_urn);
CREATE INDEX IF NOT EXISTS idx_stat_versions_section ON statutory_versions(section_urn, valid_from);
CREATE INDEX IF NOT EXISTS idx_amend_ops_target ON amendment_operations(target_section_urn, effective_date);


-- 13. Typed Knowledge Graph Nodes & Edges per GRAPH-01 & GRAPH-02
CREATE TABLE IF NOT EXISTS graph_nodes (
    id TEXT PRIMARY KEY,
    node_type TEXT NOT NULL,
    label TEXT NOT NULL,
    canonical_urn TEXT,
    properties_json TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS graph_edges (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    edge_type TEXT NOT NULL,
    treatment TEXT,
    properties_json TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (source_id) REFERENCES graph_nodes(id) ON DELETE CASCADE,
    FOREIGN KEY (target_id) REFERENCES graph_nodes(id) ON DELETE CASCADE,
    UNIQUE (source_id, target_id, edge_type)
);

CREATE INDEX IF NOT EXISTS idx_graph_nodes_type ON graph_nodes(node_type);
CREATE INDEX IF NOT EXISTS idx_graph_edges_source ON graph_edges(source_id, edge_type);
CREATE INDEX IF NOT EXISTS idx_graph_edges_target ON graph_edges(target_id, edge_type);


-- 14. Offline Lexical Full-Text Search Index (FTS5) per SEARCH-01
CREATE VIRTUAL TABLE IF NOT EXISTS fts_documents USING fts5(
    doc_id UNINDEXED,
    doc_type UNINDEXED,
    canonical_urn UNINDEXED,
    title,
    body,
    tokenize='porter unicode61'
);


-- 15. Schema Migrations & 1:N Edge Evidence per GRAPH-03
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS edge_evidence (
    id TEXT PRIMARY KEY,
    edge_id TEXT NOT NULL,
    source_paragraph TEXT,
    relevant_passage TEXT,
    extraction_method TEXT NOT NULL,
    extractor_version TEXT NOT NULL DEFAULT '0.1.0',
    confidence REAL NOT NULL DEFAULT 0.0,
    verification_status TEXT NOT NULL DEFAULT 'AWAITING_REVIEW',
    applicable_date TEXT,
    jurisdiction TEXT,
    source_sha256 TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (edge_id) REFERENCES graph_edges(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_edge_evidence_edge ON edge_evidence(edge_id);
CREATE INDEX IF NOT EXISTS idx_edge_evidence_status ON edge_evidence(verification_status);
