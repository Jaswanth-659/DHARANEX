import React, { useMemo, useRef } from "react";
import ForceGraph2D, { type ForceGraphMethods } from "react-force-graph-2d";
import type {
  GraphNode,
  NeighborhoodEdge,
  NodeType,
} from "../types/graph";

const NODE_COLORS: Record<NodeType, string> = {
  JUDGMENT: "#38bdf8",
  ACT: "#34d399",
  SECTION: "#10b981",
  SUBSECTION: "#6ee7b7",
  COURT: "#a78bfa",
  JUDGE: "#c084fc",
  JURISDICTION: "#818cf8",
  LEGAL_PRINCIPLE: "#f59e0b",
  LEGAL_ISSUE: "#fb923c",
  PARAGRAPH: "#64748b",
  AMENDMENT: "#f43f5e",
  PARTY: "#94a3b8",
};

interface GraphCanvasProps {
  nodes: GraphNode[];
  edges: NeighborhoodEdge[];
  selectedNodeId: string | null;
  highlightedIds: Set<string>;
  showRelationships: boolean;
  onSelectNode: (node: GraphNode) => void;
  onSelectEdge: (edge: NeighborhoodEdge) => void;
}

export const GraphCanvas: React.FC<GraphCanvasProps> = ({
  nodes,
  edges,
  selectedNodeId,
  highlightedIds,
  showRelationships,
  onSelectNode,
  onSelectEdge,
}) => {
  const fgRef = useRef<ForceGraphMethods | undefined>(undefined);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const degreeMap = useMemo(() => {
    const map = new Map<string, number>();
    edges.forEach((e) => {
      map.set(e.source_id, (map.get(e.source_id) ?? 0) + 1);
      map.set(e.target_id, (map.get(e.target_id) ?? 0) + 1);
    });
    return map;
  }, [edges]);

  const graphData = useMemo(
    () => ({
      nodes: nodes.map((n) => ({
        ...n,
        val: Math.max(2, Math.min(10, 2 + (degreeMap.get(n.id) ?? 0))),
      })),
      links: showRelationships
        ? edges.map((e) => ({
            ...e,
            source: e.source_id,
            target: e.target_id,
          }))
        : [],
    }),
    [nodes, edges, degreeMap, showRelationships]
  );

  const toggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      containerRef.current.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  };

  return (
    <div ref={containerRef} style={{ width: "100%", height: "100%", position: "relative" }}>
      <div className="toolbar-overlay">
        <button
          type="button"
          onClick={() => fgRef.current?.zoomToFit(350, 40)}
          title="Fit graph to screen"
        >
          Fit
        </button>
        <button
          type="button"
          onClick={() => fgRef.current?.d3ReheatSimulation()}
          title="Reset graph layout"
        >
          Reset Layout
        </button>
        <button type="button" onClick={toggleFullscreen} title="Fullscreen">
          Fullscreen
        </button>
      </div>

      {nodes.length > 0 && (
        <ForceGraph2D
          ref={fgRef}
          graphData={graphData}
          backgroundColor="#090d14"
          nodeLabel={(n: any) => `${n.label} (${n.node_type})`}
          linkLabel={(l: any) =>
            `${l.edge_type} [${l.verification_summary?.effective_status ?? "NO_EVIDENCE"}]`
          }
          linkDirectionalArrowLength={5}
          linkDirectionalArrowRelPos={0.9}
          linkLineDash={(l: any) => {
            const st = l.verification_summary?.effective_status;
            if (st === "VERIFIED_ONLY") return null;
            if (st === "AMBIGUOUS") return [2, 4];
            return [6, 4]; // UNVERIFIED_AI, MIXED_EVIDENCE, AWAITING_REVIEW, NO_EVIDENCE
          }}
          linkColor={(l: any) => {
            const st = l.verification_summary?.effective_status;
            if (st === "VERIFIED_ONLY") return "#22c55e";
            if (st === "MIXED_EVIDENCE") return "#f59e0b";
            return "#64748b";
          }}
          nodeCanvasObject={(node: any, ctx, globalScale) => {
            const radius = Math.sqrt(node.val || 3) * 3.2;
            const color = NODE_COLORS[node.node_type as NodeType] ?? "#94a3b8";
            const isSelected = node.id === selectedNodeId;
            const isHighlighted = highlightedIds.has(node.id);

            ctx.beginPath();
            ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false);
            ctx.fillStyle = color;
            ctx.fill();

            if (isSelected || isHighlighted) {
              ctx.lineWidth = 2.2 / globalScale;
              ctx.strokeStyle = isSelected ? "#ffffff" : "#facc15";
              ctx.stroke();
            }

            if (globalScale >= 0.8 || isSelected) {
              const fontSize = Math.max(10 / globalScale, 3.5);
              ctx.font = `${fontSize}px Sans-Serif`;
              ctx.fillStyle = "#e5e7eb";
              ctx.textAlign = "center";
              ctx.fillText(String(node.label).slice(0, 32), node.x, node.y + radius + fontSize);
            }
          }}
          onNodeClick={(n: any) => onSelectNode(n as GraphNode)}
          onLinkClick={(l: any) => onSelectEdge(l as NeighborhoodEdge)}
        />
      )}
    </div>
  );
};
