import type {
  ArchiveBucket,
  DocumentProvenanceResponse,
  EdgeEvidenceResponse,
  EffectiveVerificationStatus,
  HealthResponse,
  NeighborhoodResponse,
  NodeDetailResponse,
  NodeType,
  EdgeType,
  SearchResponse,
} from "../types/graph";

const API_BASE = "/api";

async function fetchJson<T>(url: string): Promise<T> {
  const resp = await fetch(url, {
    headers: { Accept: "application/json" },
  });
  if (!resp.ok) {
    const text = await resp.text().catch(() => resp.statusText);
    throw new Error(`API error (${resp.status}): ${text}`);
  }
  return (await resp.json()) as T;
}

export const apiClient = {
  getHealth: (): Promise<HealthResponse> => fetchJson(`${API_BASE}/health`),

  searchEntities: (params: {
    q: string;
    nodeType?: NodeType | "";
    archive?: ArchiveBucket;
    limit?: number;
  }): Promise<SearchResponse> => {
    const sp = new URLSearchParams();
    sp.set("q", params.q);
    if (params.nodeType) sp.set("node_type", params.nodeType);
    if (params.archive) sp.set("archive", params.archive);
    sp.set("limit", String(params.limit ?? 25));
    return fetchJson(`${API_BASE}/search?${sp.toString()}`);
  },

  getNeighborhood: (
    nodeId: string,
    opts?: {
      depth?: number;
      limit?: number;
      nodeTypes?: NodeType[];
      edgeTypes?: EdgeType[];
      jurisdiction?: string;
      court?: string;
      dateFrom?: string;
      dateTo?: string;
      verificationStatuses?: EffectiveVerificationStatus[];
    }
  ): Promise<NeighborhoodResponse> => {
    const sp = new URLSearchParams();
    sp.set("depth", String(opts?.depth ?? 1));
    sp.set("limit", String(opts?.limit ?? 100));
    opts?.nodeTypes?.forEach((t) => sp.append("node_types", t));
    opts?.edgeTypes?.forEach((e) => sp.append("edge_types", e));
    if (opts?.jurisdiction) sp.set("jurisdiction", opts.jurisdiction);
    if (opts?.court) sp.set("court", opts.court);
    if (opts?.dateFrom) sp.set("date_from", opts.dateFrom);
    if (opts?.dateTo) sp.set("date_to", opts.dateTo);
    opts?.verificationStatuses?.forEach((v) => sp.append("verification_statuses", v));
    return fetchJson(`${API_BASE}/graph/neighborhood/${encodeURIComponent(nodeId)}?${sp.toString()}`);
  },

  getNodeDetail: (nodeId: string): Promise<NodeDetailResponse> =>
    fetchJson(`${API_BASE}/nodes/${encodeURIComponent(nodeId)}`),

  getEdgeEvidence: (edgeId: string): Promise<EdgeEvidenceResponse> =>
    fetchJson(`${API_BASE}/edges/${encodeURIComponent(edgeId)}/evidence`),

  getDocumentProvenance: (sha256: string): Promise<DocumentProvenanceResponse> =>
    fetchJson(`${API_BASE}/documents/${encodeURIComponent(sha256)}/provenance`),
};
