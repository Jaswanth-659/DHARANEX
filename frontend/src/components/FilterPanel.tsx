import React from "react";
import type {
  EdgeType,
  EffectiveVerificationStatus,
  NodeType,
} from "../types/graph";

const ALL_NODE_TYPES: NodeType[] = [
  "JUDGMENT",
  "ACT",
  "SECTION",
  "SUBSECTION",
  "COURT",
  "JUDGE",
  "JURISDICTION",
  "LEGAL_PRINCIPLE",
  "LEGAL_ISSUE",
  "AMENDMENT",
  "PARAGRAPH",
  "PARTY",
];

const ALL_EDGE_TYPES: EdgeType[] = [
  "CITES",
  "FOLLOWS",
  "APPLIES",
  "DISTINGUISHES",
  "OVERRULES",
  "REVERSES",
  "AFFIRMS",
  "AMENDS",
  "REPEALS",
  "INTERPRETS",
  "SUPPORTS",
  "CONTRADICTS",
  "CONTAINS",
  "RAISES",
  "DECIDED_BY",
  "PART_OF",
];

const ALL_VERIFICATION_STATUSES: EffectiveVerificationStatus[] = [
  "VERIFIED_ONLY",
  "MIXED_EVIDENCE",
  "UNVERIFIED_AI",
  "AMBIGUOUS",
  "AWAITING_REVIEW",
  "NO_EVIDENCE",
];

export interface GraphFilters {
  nodeTypes: NodeType[];
  edgeTypes: EdgeType[];
  verificationStatuses: EffectiveVerificationStatus[];
  jurisdiction: string;
  court: string;
  dateFrom: string;
  dateTo: string;
  showRelationships: boolean;
}

interface FilterPanelProps {
  filters: GraphFilters;
  onChange: (next: GraphFilters) => void;
  onApply: () => void;
  onReset: () => void;
}

export const FilterPanel: React.FC<FilterPanelProps> = ({
  filters,
  onChange,
  onApply,
  onReset,
}) => {
  const toggleItem = <T extends string>(arr: T[], item: T): T[] =>
    arr.includes(item) ? arr.filter((x) => x !== item) : [...arr, item];

  return (
    <>
      <div className="panel-card">
        <h3 className="panel-title">Graph Filters</h3>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <label style={{ fontSize: 12 }}>
            Jurisdiction
            <input
              aria-label="Filter jurisdiction"
              placeholder="e.g. sci, central, delhi"
              value={filters.jurisdiction}
              onChange={(e) => onChange({ ...filters, jurisdiction: e.target.value })}
              style={{ width: "100%", marginTop: 4 }}
            />
          </label>
          <label style={{ fontSize: 12 }}>
            Court
            <input
              aria-label="Filter court"
              placeholder="e.g. Supreme Court"
              value={filters.court}
              onChange={(e) => onChange({ ...filters, court: e.target.value })}
              style={{ width: "100%", marginTop: 4 }}
            />
          </label>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
            <label style={{ fontSize: 12 }}>
              From
              <input
                type="date"
                aria-label="Date from"
                value={filters.dateFrom}
                onChange={(e) => onChange({ ...filters, dateFrom: e.target.value })}
                style={{ width: "100%", marginTop: 4 }}
              />
            </label>
            <label style={{ fontSize: 12 }}>
              To
              <input
                type="date"
                aria-label="Date to"
                value={filters.dateTo}
                onChange={(e) => onChange({ ...filters, dateTo: e.target.value })}
                style={{ width: "100%", marginTop: 4 }}
              />
            </label>
          </div>
          <label style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 6 }}>
            <input
              type="checkbox"
              checked={filters.showRelationships}
              onChange={(e) =>
                onChange({ ...filters, showRelationships: e.target.checked })
              }
            />
            Show relationship edges
          </label>
        </div>
      </div>

      <div className="panel-card">
        <h3 className="panel-title">Node Types</h3>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
          {ALL_NODE_TYPES.map((nt) => {
            const active = filters.nodeTypes.includes(nt);
            return (
              <button
                key={nt}
                type="button"
                aria-pressed={active}
                onClick={() =>
                  onChange({ ...filters, nodeTypes: toggleItem(filters.nodeTypes, nt) })
                }
                style={{
                  fontSize: 11,
                  padding: "3px 6px",
                  borderColor: active ? "var(--accent)" : undefined,
                  background: active ? "rgba(56,189,248,0.18)" : undefined,
                }}
              >
                {nt}
              </button>
            );
          })}
        </div>
      </div>

      <div className="panel-card">
        <h3 className="panel-title">Relationship Types</h3>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
          {ALL_EDGE_TYPES.map((et) => {
            const active = filters.edgeTypes.includes(et);
            return (
              <button
                key={et}
                type="button"
                aria-pressed={active}
                onClick={() =>
                  onChange({ ...filters, edgeTypes: toggleItem(filters.edgeTypes, et) })
                }
                style={{
                  fontSize: 11,
                  padding: "3px 6px",
                  borderColor: active ? "var(--accent)" : undefined,
                  background: active ? "rgba(56,189,248,0.18)" : undefined,
                }}
              >
                {et}
              </button>
            );
          })}
        </div>
      </div>

      <div className="panel-card">
        <h3 className="panel-title">Verification Status</h3>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
          {ALL_VERIFICATION_STATUSES.map((vs) => {
            const active = filters.verificationStatuses.includes(vs);
            return (
              <button
                key={vs}
                type="button"
                aria-pressed={active}
                onClick={() =>
                  onChange({
                    ...filters,
                    verificationStatuses: toggleItem(filters.verificationStatuses, vs),
                  })
                }
                style={{
                  fontSize: 11,
                  padding: "3px 6px",
                  borderColor: active ? "var(--accent)" : undefined,
                  background: active ? "rgba(56,189,248,0.18)" : undefined,
                }}
              >
                {vs}
              </button>
            );
          })}
        </div>
      </div>

      <div style={{ display: "flex", gap: 8 }}>
        <button type="button" className="btn-primary" onClick={onApply} style={{ flex: 1 }}>
          Apply Filters
        </button>
        <button type="button" onClick={onReset}>
          Reset
        </button>
      </div>
    </>
  );
};
