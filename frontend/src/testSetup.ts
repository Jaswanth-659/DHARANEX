import "@testing-library/jest-dom";
import React from "react";
import { vi } from "vitest";

// Mock react-force-graph-2d Canvas component in jsdom tests while exposing clickable test hooks
vi.mock("react-force-graph-2d", () => {
  return {
    default: ({ graphData, onNodeClick, onLinkClick }: any) => {
      return React.createElement(
        "div",
        { "data-testid": "mock-force-graph" },
        graphData.nodes.map((n: any) =>
          React.createElement(
            "button",
            {
              key: n.id,
              type: "button",
              "data-testid": `graph-node-${n.id}`,
              onClick: () => onNodeClick?.(n),
            },
            n.label
          )
        ),
        graphData.links.map((l: any) =>
          React.createElement(
            "button",
            {
              key: l.id,
              type: "button",
              "data-testid": `graph-edge-${l.id}`,
              onClick: () => onLinkClick?.(l),
            },
            `${l.edge_type}:${l.verification_summary?.effective_status}`
          )
        )
      );
    },
  };
});
