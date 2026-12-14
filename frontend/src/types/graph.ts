export type NodeType =
  | "JURISDICTION"
  | "COURT"
  | "JUDGE"
  | "JUDGMENT"
  | "ACT"
  | "SECTION"
  | "SUBSECTION"
  | "LEGAL_PRINCIPLE"
  | "LEGAL_ISSUE"
  | "PARAGRAPH"
  | "AMENDMENT"
  | "PARTY";

export type EdgeType =
  | "DECIDED_BY"
  | "CITES"
  | "FOLLOWS"
  | "APPLIES"
  | "DISTINGUISHES"
  | "OVERRULES"
  | "REVERSES"
  | "AFFIRMS"
  | "AMENDS"
  | "REPEALS"
  | "INTERPRETS"
  | "SUPPORTS"
  | "CONTRADICTS"
  | "CONTAINS"
  | "RAISES"
  | "PART_OF";

export type EffectiveVerificationStatus =
  | "VERIFIED_ONLY"
  | "MIXED_EVIDENCE"
  | "UNVERIFIED_AI"
  | "AMBIGUOUS"
  | "AWAITING_REVIEW"
  | "NO_EVIDENCE";

export type ArchiveBucket = "ALL" | "MAIN_ARCHIVE" | "HISTORICAL_ARCHIVE";

export interface GraphNode {
  id: string;
  node_type: NodeType;
  label: string;
  canonical_urn?: string | null;
  properties: Record<string, unknown>;
}

export interface EdgeVerificationSummary {
  edge_id: string;
  total_evidence: number;
  verified_count: number;
  unverified_count: number;
  ambiguous_count: number;
  awaiting_review_count: number;
  effective_status: EffectiveVerificationStatus;
}

export interface NeighborhoodEdge {
  id: string;
  source_id: string;
  target_id: string;
  edge_type: EdgeType;
  treatment?: string | null;
  properties: Record<string, unknown>;
  verification_summary: EdgeVerificationSummary;
}

export interface NeighborhoodResponse {
  center_node_id: string;
  depth: number;
  limit: number;
  truncated: boolean;
  nodes: GraphNode[];
  edges: NeighborhoodEdge[];
}

export interface SearchResultItem {
  id: string;
  node_type?: NodeType | null;
  label: string;
  canonical_urn?: string | null;
  snippet?: string | null;
  bm25_score?: number | null;
  archive_bucket: "MAIN_ARCHIVE" | "HISTORICAL_ARCHIVE";
  has_historical_law_indicator: boolean;
}

export interface SearchResponse {
  query: string;
  total: number;
  items: SearchResultItem[];
}

export interface HealthResponse {
  status: string;
  bind_host: string;
  node_count: number;
  edge_count: number;
  evidence_count: number;
  decision_count: number;
  statutory_version_count: number;
}

export interface NodeDetailResponse {
  node: GraphNode;
  archive_bucket: string;
  has_historical_law_indicator: boolean;
  historical_law_note?: string | null;
  citation_aliases: Array<Record<string, unknown>>;
  provenance_sha256?: string | null;
  statutory_versions: Array<{
    version_number: number;
    valid_from: string;
    valid_to?: string | null;
    status: string;
    text: string;
  }>;
  connected_edge_count: number;
}

export interface EdgeEvidenceRecord {
  id: string;
  edge_id: string;
  source_paragraph?: string | null;
  relevant_passage?: string | null;
  extraction_method: string;
  extractor_version: string;
  confidence: number;
  verification_status: string;
  applicable_date?: string | null;
  jurisdiction?: string | null;
  source_sha256?: string | null;
}

export interface EdgeEvidenceResponse {
  edge_id: string;
  source_id: string;
  target_id: string;
  edge_type: EdgeType;
  treatment?: string | null;
  effective_status: EffectiveVerificationStatus;
  verified_count: number;
  unverified_count: number;
  ambiguous_count: number;
  awaiting_review_count: number;
  evidence: EdgeEvidenceRecord[];
}

export interface DocumentProvenanceResponse {
  sha256: string;
  file_size_bytes: number;
  mime_type: string;
  vault_relative_path: string;
  integrity_verified_at: string;
  acquisitions: Array<Record<string, unknown>>;
}
