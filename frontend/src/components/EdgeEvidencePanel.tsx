import React from "react";
import type { EdgeEvidenceResponse } from "../types/graph";

interface EdgeEvidencePanelProps {
  edgeEvidence: EdgeEvidenceResponse | null;
  loading: boolean;
}

export const EdgeEvidencePanel: React.FC<EdgeEvidencePanelProps> = ({
  edgeEvidence,
  loading,
}) => {
  if (loading) {
    return (
      <div className="panel-card">
        <p style={{ color: "var(--text-muted)", margin: 0 }}>Loading relationship evidence...</p>
      </div>
    );
  }

  if (!edgeEvidence) {
    return (
      <div className="panel-card">
        <h3 className="panel-title">Relationship Evidence</h3>
        <p style={{ color: "var(--text-muted)", margin: 0, fontSize: 13 }}>
          Click any relationship edge on the graph to inspect its supporting passages,
          extraction method, and verification status.
        </p>
      </div>
    );
  }

  const badgeClass =
    edgeEvidence.effective_status === "VERIFIED_ONLY"
      ? "badge-verified"
      : edgeEvidence.effective_status === "MIXED_EVIDENCE"
      ? "badge-mixed"
      : "badge-unverified";

  return (
    <div className="panel-card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <strong>{edgeEvidence.edge_type}</strong>
        <span className={`badge ${badgeClass}`}>{edgeEvidence.effective_status}</span>
      </div>

      <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
        Verified: {edgeEvidence.verified_count} · Unverified AI: {edgeEvidence.unverified_count} ·
        Ambiguous: {edgeEvidence.ambiguous_count} · Awaiting Review:{" "}
        {edgeEvidence.awaiting_review_count}
      </div>

      {edgeEvidence.evidence.length === 0 ? (
        <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
          No evidence records attached to this relationship yet.
        </div>
      ) : (
        edgeEvidence.evidence.map((ev) => (
          <div
            key={ev.id}
            style={{
              border: "1px solid var(--border)",
              borderRadius: 6,
              padding: 8,
              fontSize: 12,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
              <span className="badge">{ev.verification_status}</span>
              <span style={{ color: "var(--text-muted)" }}>
                {ev.extraction_method} v{ev.extractor_version} ({Math.round(ev.confidence * 100)}%)
              </span>
            </div>
            {ev.source_paragraph && <div>Paragraph: {ev.source_paragraph}</div>}
            {ev.relevant_passage && (
              <blockquote style={{ margin: "4px 0", paddingLeft: 8, borderLeft: "2px solid var(--border)" }}>
                {ev.relevant_passage}
              </blockquote>
            )}
            {ev.applicable_date && (
              <div style={{ color: "var(--text-muted)" }}>Date: {ev.applicable_date}</div>
            )}
          </div>
        ))
      )}
    </div>
  );
};
