import React, { useEffect, useState } from "react";
import { apiClient } from "./api/client";
import { EdgeEvidencePanel } from "./components/EdgeEvidencePanel";
import { FilterPanel, type GraphFilters } from "./components/FilterPanel";
import { GraphCanvas } from "./components/GraphCanvas";
import { NodeInspector } from "./components/NodeInspector";
import { SearchBar } from "./components/SearchBar";
import type {
  ArchiveBucket,
  DocumentProvenanceResponse,
  EdgeEvidenceResponse,
  GraphNode,
  HealthResponse,
  NeighborhoodEdge,
  NodeDetailResponse,
  SearchResultItem,
} from "./types/graph";

const INITIAL_FILTERS: GraphFilters = {
  nodeTypes: [],
  edgeTypes: [],
  verificationStatuses: [],
  jurisdiction: "",
  court: "",
  dateFrom: "",
  dateTo: "",
  showRelationships: true,
};

export const App: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [archive, setArchive] = useState<ArchiveBucket>("ALL");
  const [searchResults, setSearchResults] = useState<SearchResultItem[]>([]);
  const [searching, setSearching] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);

  const [filters, setFilters] = useState<GraphFilters>(INITIAL_FILTERS);
  const [nodes, setNodes] = useState<GraphNode[]>([]);
  const [edges, setEdges] = useState<NeighborhoodEdge[]>([]);
  const [expandedNodeIds, setExpandedNodeIds] = useState<Set<string>>(new Set());
  const [expansionHistory, setExpansionHistory] = useState<Map<string, { nodeIds: string[]; edgeIds: string[] }>>(new Map());

  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [nodeDetail, setNodeDetail] = useState<NodeDetailResponse | null>(null);
  const [loadingNode, setLoadingNode] = useState(false);

  const [edgeEvidence, setEdgeEvidence] = useState<EdgeEvidenceResponse | null>(null);
  const [loadingEdge, setLoadingEdge] = useState(false);

  const [provenance, setProvenance] = useState<DocumentProvenanceResponse | null>(null);

  useEffect(() => {
    apiClient
      .getHealth()
      .then(setHealth)
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, []);

  const loadNeighborhood = async (centerId: string, merge: boolean) => {
    setError(null);
    const res = await apiClient.getNeighborhood(centerId, {
      depth: 1,
      limit: 100,
      nodeTypes: filters.nodeTypes.length ? filters.nodeTypes : undefined,
      edgeTypes: filters.edgeTypes.length ? filters.edgeTypes : undefined,
      jurisdiction: filters.jurisdiction || undefined,
      court: filters.court || undefined,
      dateFrom: filters.dateFrom || undefined,
      dateTo: filters.dateTo || undefined,
      verificationStatuses: filters.verificationStatuses.length
        ? filters.verificationStatuses
        : undefined,
    });

    if (!merge) {
      setNodes(res.nodes);
      setEdges(res.edges);
      setExpandedNodeIds(new Set([centerId]));
      setExpansionHistory(new Map());
    } else {
      const addedNodeIds: string[] = [];
      const addedEdgeIds: string[] = [];
      setNodes((prev) => {
        const existing = new Set(prev.map((n) => n.id));
        const additions = res.nodes.filter((n) => {
          if (!existing.has(n.id)) {
            addedNodeIds.push(n.id);
            return true;
          }
          return false;
        });
        return [...prev, ...additions];
      });
      setEdges((prev) => {
        const existing = new Set(prev.map((e) => e.id));
        const additions = res.edges.filter((e) => {
          if (!existing.has(e.id)) {
            addedEdgeIds.push(e.id);
            return true;
          }
          return false;
        });
        return [...prev, ...additions];
      });
      setExpandedNodeIds((prev) => new Set([...prev, centerId]));
      setExpansionHistory((prev) => {
        const next = new Map(prev);
        next.set(centerId, { nodeIds: addedNodeIds, edgeIds: addedEdgeIds });
        return next;
      });
    }
  };

  const handleSearch = async () => {
    setSearching(true);
    setError(null);
    setHasSearched(true);
    try {
      const res = await apiClient.searchEntities({
        q: query,
        archive,
        limit: 25,
      });
      setSearchResults(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setSearchResults([]);
    } finally {
      setSearching(false);
    }
  };

  const selectNode = async (nodeId: string, resetGraph = false) => {
    setSelectedNodeId(nodeId);
    setProvenance(null);
    setLoadingNode(true);
    setError(null);
    try {
      const [detail] = await Promise.all([
        apiClient.getNodeDetail(nodeId),
        loadNeighborhood(nodeId, !resetGraph && nodes.length > 0),
      ]);
      setNodeDetail(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoadingNode(false);
    }
  };

  const handleExpandNode = async (nodeId: string) => {
    try {
      await loadNeighborhood(nodeId, true);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const handleCollapseNode = (nodeId: string) => {
    const added = expansionHistory.get(nodeId);
    if (!added) return;
    const removeNodes = new Set(added.nodeIds);
    const removeEdges = new Set(added.edgeIds);
    setNodes((prev) => prev.filter((n) => !removeNodes.has(n.id)));
    setEdges((prev) => prev.filter((e) => !removeEdges.has(e.id)));
    setExpandedNodeIds((prev) => {
      const next = new Set(prev);
      next.delete(nodeId);
      return next;
    });
  };

  const handleSelectEdge = async (edge: NeighborhoodEdge) => {
    setLoadingEdge(true);
    setError(null);
    try {
      const ev = await apiClient.getEdgeEvidence(edge.id);
      setEdgeEvidence(ev);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoadingEdge(false);
    }
  };

  const handleInspectProvenance = async (sha256: string) => {
    try {
      const prov = await apiClient.getDocumentProvenance(sha256);
      setProvenance(prov);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const highlightedIds = new Set(searchResults.map((r) => r.id));

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span>DHARANEX</span>
          <span className="brand-badge">Offline Legal Knowledge Graph</span>
        </div>

        <SearchBar
          query={query}
          archive={archive}
          results={searchResults}
          loading={searching}
          onQueryChange={setQuery}
          onArchiveChange={setArchive}
          onSearchSubmit={handleSearch}
          onSelectResult={(item) => selectNode(item.id, true)}
        />

        {health && (
          <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
            Nodes: <strong>{health.node_count}</strong> · Edges:{" "}
            <strong>{health.edge_count}</strong> · Evidence:{" "}
            <strong>{health.evidence_count}</strong>
          </div>
        )}
      </header>

      {error && (
        <div className="error-box" role="alert">
          {error}
        </div>
      )}

      <div className="workspace">
        <aside className="sidebar">
          <FilterPanel
            filters={filters}
            onChange={setFilters}
            onApply={() => {
              if (selectedNodeId) {
                loadNeighborhood(selectedNodeId, false).catch((err) =>
                  setError(err instanceof Error ? err.message : String(err))
                );
              }
            }}
            onReset={() => {
              setFilters(INITIAL_FILTERS);
              if (selectedNodeId) {
                loadNeighborhood(selectedNodeId, false).catch((err) =>
                  setError(err instanceof Error ? err.message : String(err))
                );
              }
            }}
          />
        </aside>

        <main className="canvas-area">
          <GraphCanvas
            nodes={nodes}
            edges={edges}
            selectedNodeId={selectedNodeId}
            highlightedIds={highlightedIds}
            showRelationships={filters.showRelationships}
            onSelectNode={(n) => selectNode(n.id, false)}
            onSelectEdge={handleSelectEdge}
          />

          {nodes.length === 0 && (
            <div className="state-banner">
              <div className="state-banner-card">
                {health && health.node_count === 0 ? (
                  <>
                    <h3 style={{ marginTop: 0 }}>Knowledge Graph Is Empty</h3>
                    <p style={{ fontSize: 13 }}>
                      No legal entities are currently ingested in SQLite. Ingest verified primary
                      sources to explore them here—DHARANEX never fabricates graph data.
                    </p>
                  </>
                ) : hasSearched && searchResults.length === 0 ? (
                  <>
                    <h3 style={{ marginTop: 0 }}>No Matching Entities Found</h3>
                    <p style={{ fontSize: 13 }}>
                      No records matched "{query}". Try broadening your search or switching Archive scope.
                    </p>
                  </>
                ) : (
                  <>
                    <h3 style={{ marginTop: 0 }}>Search or Select an Entity</h3>
                    <p style={{ fontSize: 13 }}>
                      Start from any judgment, Act, section, or legal principle to load its bounded
                      neighbourhood and inspect evidence-backed connections.
                    </p>
                  </>
                )}
              </div>
            </div>
          )}

          {nodes.length > 0 && nodes.length <= 2 && edges.length <= 1 && (
            <div
              style={{
                position: "absolute",
                bottom: 12,
                left: 12,
                background: "rgba(17,24,39,0.88)",
                border: "1px solid var(--border)",
                padding: "6px 10px",
                borderRadius: 6,
                fontSize: 12,
                color: "var(--text-muted)",
              }}
            >
              Sparse neighbourhood: {nodes.length} node(s), {edges.length} edge(s).
            </div>
          )}
        </main>

        <aside className="inspector">
          <NodeInspector
            detail={nodeDetail}
            provenance={provenance}
            loading={loadingNode}
            isExpanded={selectedNodeId ? expandedNodeIds.has(selectedNodeId) : false}
            onExpandNode={handleExpandNode}
            onCollapseNode={handleCollapseNode}
            onInspectProvenance={handleInspectProvenance}
          />
          <EdgeEvidencePanel edgeEvidence={edgeEvidence} loading={loadingEdge} />
        </aside>
      </div>
    </div>
  );
};
