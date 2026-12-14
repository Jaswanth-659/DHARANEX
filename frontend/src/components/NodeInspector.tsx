import React from "react";
import type {
  DocumentProvenanceResponse,
  NodeDetailResponse,
} from "../types/graph";

interface NodeInspectorProps {
  detail: NodeDetailResponse | null;
  provenance: DocumentProvenanceResponse | null;
  loading: boolean;
  isExpanded: boolean;
  onExpandNode: (nodeId: string) => void;
  onCollapseNode: (nodeId: string) => void;
  onInspectProvenance: (sha256: string) => void;
}

export const NodeInspector: React.FC<NodeInspectorProps> = ({
  detail,
  provenance,
  loading,
  isExpanded,
  onExpandNode,
  onCollapseNode,
  onInspectProvenance,
}) => {
  if (loading) {
    return (
      <div className="panel-card">
        <p style={{ color: "var(--text-muted)", margin: 0 }}>Loading node details...</p>
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="panel-card">
        <h3 className="panel-title">Node Inspector</h3>
        <p style={{ color: "var(--text-muted)", margin: 0, fontSize: 13 }}>
          Select a node in the graph or search results to inspect its canonical identity,
          connected provisions, amendment history, and provenance.
        </p>
      </div>
    );
  }

  const { node } = detail;

  return (
    <div className="panel-card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
          <span className="badge">{node.node_type}</span>
          <span className="badge">{detail.archive_bucket}</span>
        </div>
        <h3 style={{ margin: "8px 0 4px 0", fontSize: 16 }}>{node.label}</h3>
        {node.canonical_urn && (
          <div style={{ fontSize: 11, color: "var(--text-muted)", wordBreak: "break-all" }}>
            URN: {node.canonical_urn}
          </div>
        )}
      </div>

      {detail.has_historical_law_indicator && (
        <div
          className="panel-card"
          style={{
            borderColor: "rgba(251, 191, 36, 0.45)",
            background: "rgba(251, 191, 36, 0.08)",
            fontSize: 12,
          }}
        >
          <span className="badge badge-historical" style={{ marginBottom: 4 }}>
            Historical Law Indicator
          </span>
          <div>
            {detail.historical_law_note ||
              "Linked to a repealed or superseded statutory version."}
          </div>
        </div>
      )}

      <div style={{ display: "flex", gap: 8 }}>
        <button
          type="button"
          className="btn-primary"
          onClick={() => onExpandNode(node.id)}
          style={{ flex: 1 }}
        >
          Expand Connected
        </button>
        <button
          type="button"
          onClick={() => onCollapseNode(node.id)}
          disabled={!isExpanded}
        >
          Collapse Branch
        </button>
      </div>

      <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
        Connected edges in DB: <strong>{detail.connected_edge_count}</strong>
      </div>

      {detail.citation_aliases.length > 0 && (
        <div>
          <h4 className="panel-title">Citation Aliases</h4>
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12 }}>
            {detail.citation_aliases.map((al, i) => (
              <li key={i}>
                {String(al.citation_raw ?? al.citation_normalized)} (
                {String(al.citation_type)})
              </li>
            ))}
          </ul>
        </div>
      )}

      {detail.statutory_versions.length > 0 && (
        <div>
          <h4 className="panel-title">Statutory Version Timeline</h4>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {detail.statutory_versions.map((v) => (
              <div
                key={v.version_number}
                style={{
                  border: "1px solid var(--border)",
                  borderRadius: 6,
                  padding: 6,
                  fontSize: 12,
                }}
              >
                <div>
                  <strong>v{v.version_number}</strong> ({v.status}) — {v.valid_from} to{" "}
                  {v.valid_to ?? "Present"}
                </div>
                <div style={{ color: "var(--text-muted)", marginTop: 4 }}>{v.text}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {detail.provenance_sha256 && (
        <div>
          <h4 className="panel-title">Source Provenance</h4>
          <button
            type="button"
            onClick={() => onInspectProvenance(detail.provenance_sha256!)}
            style={{ width: "100%", fontSize: 12 }}
          >
            Inspect Provenance ({detail.provenance_sha256.slice(0, 12)}...)
          </button>
          {provenance && (
            <div style={{ marginTop: 8, fontSize: 12, color: "var(--text-muted)" }}>
              <div>Vault Path: {provenance.vault_relative_path}</div>
              <div>Size: {provenance.file_size_bytes} bytes</div>
              <div>Acquisitions: {provenance.acquisitions.length}</div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
