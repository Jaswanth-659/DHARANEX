import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../../App";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", () => ({
  apiClient: {
    getHealth: vi.fn(),
    searchEntities: vi.fn(),
    getNeighborhood: vi.fn(),
    getNodeDetail: vi.fn(),
    getEdgeEvidence: vi.fn(),
    getDocumentProvenance: vi.fn(),
  },
}));

const mockedApi = vi.mocked(apiClient);

describe("DHARANEX Legal Knowledge Graph Explorer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders empty graph state cleanly when database has 0 nodes (never fabricates data)", async () => {
    mockedApi.getHealth.mockResolvedValue({
      status: "ok",
      bind_host: "127.0.0.1",
      node_count: 0,
      edge_count: 0,
      evidence_count: 0,
      decision_count: 0,
      statutory_version_count: 0,
    });

    render(<App />);
    expect(await screen.findByText("Knowledge Graph Is Empty")).toBeInTheDocument();
  });

  it("supports search, node selection, sparse graph indicator, progressive expansion, collapse, filters, and edge evidence inspection", async () => {
    const user = userEvent.setup();

    mockedApi.getHealth.mockResolvedValue({
      status: "ok",
      bind_host: "127.0.0.1",
      node_count: 3,
      edge_count: 2,
      evidence_count: 2,
      decision_count: 1,
      statutory_version_count: 1,
    });

    mockedApi.searchEntities.mockResolvedValue({
      query: "2026 INSC 1188",
      total: 1,
      items: [
        {
          id: "j:1",
          node_type: "JUDGMENT",
          label: "2026 INSC 1188",
          canonical_urn: "dhnx:in:decision:sci:crl_a_5176_2026:2026-11-02:judgment:1",
          archive_bucket: "MAIN_ARCHIVE",
          has_historical_law_indicator: true,
        },
      ],
    });

    mockedApi.getNodeDetail.mockResolvedValue({
      node: {
        id: "j:1",
        node_type: "JUDGMENT",
        label: "2026 INSC 1188",
        canonical_urn: "dhnx:in:decision:sci:crl_a_5176_2026:2026-11-02:judgment:1",
        properties: {},
      },
      archive_bucket: "MAIN_ARCHIVE",
      has_historical_law_indicator: true,
      historical_law_note: "Applied historical statutory provision.",
      citation_aliases: [],
      provenance_sha256: "a".repeat(64),
      statutory_versions: [],
      connected_edge_count: 2,
    });

    // Initial sparse neighborhood (2 nodes, 1 edge)
    mockedApi.getNeighborhood
      .mockResolvedValueOnce({
        center_node_id: "j:1",
        depth: 1,
        limit: 100,
        truncated: false,
        nodes: [
          { id: "j:1", node_type: "JUDGMENT", label: "2026 INSC 1188", properties: {} },
          { id: "sec:420", node_type: "SECTION", label: "IPC Section 420", properties: {} },
        ],
        edges: [
          {
            id: "edge-1",
            source_id: "j:1",
            target_id: "sec:420",
            edge_type: "INTERPRETS",
            properties: {},
            verification_summary: {
              edge_id: "edge-1",
              total_evidence: 2,
              verified_count: 1,
              unverified_count: 1,
              ambiguous_count: 0,
              awaiting_review_count: 0,
              effective_status: "MIXED_EVIDENCE",
            },
          },
        ],
      })
      // Progressive expansion adds a 3rd node
      .mockResolvedValueOnce({
        center_node_id: "j:1",
        depth: 1,
        limit: 100,
        truncated: false,
        nodes: [
          { id: "j:1", node_type: "JUDGMENT", label: "2026 INSC 1188", properties: {} },
          { id: "prin:1", node_type: "LEGAL_PRINCIPLE", label: "Expungement of Strictures", properties: {} },
        ],
        edges: [
          {
            id: "edge-2",
            source_id: "j:1",
            target_id: "prin:1",
            edge_type: "RAISES",
            properties: {},
            verification_summary: {
              edge_id: "edge-2",
              total_evidence: 1,
              verified_count: 1,
              unverified_count: 0,
              ambiguous_count: 0,
              awaiting_review_count: 0,
              effective_status: "VERIFIED_ONLY",
            },
          },
        ],
      })
      // Filter apply call
      .mockResolvedValueOnce({
        center_node_id: "j:1",
        depth: 1,
        limit: 100,
        truncated: false,
        nodes: [{ id: "j:1", node_type: "JUDGMENT", label: "2026 INSC 1188", properties: {} }],
        edges: [],
      });

    mockedApi.getEdgeEvidence.mockResolvedValue({
      edge_id: "edge-1",
      source_id: "j:1",
      target_id: "sec:420",
      edge_type: "INTERPRETS",
      effective_status: "MIXED_EVIDENCE",
      verified_count: 1,
      unverified_count: 1,
      ambiguous_count: 0,
      awaiting_review_count: 0,
      evidence: [
        {
          id: "ev-1",
          edge_id: "edge-1",
          source_paragraph: "p12",
          relevant_passage: "Applied IPC Section 420.",
          extraction_method: "MANUAL_EDITORIAL",
          extractor_version: "1.0",
          confidence: 1.0,
          verification_status: "VERIFIED",
        },
      ],
    });

    render(<App />);

    // 1. Search
    await user.type(screen.getByLabelText("Search legal entities"), "2026 INSC 1188");
    await user.click(screen.getByRole("button", { name: "Search" }));

    const resultBtn = await screen.findByRole("button", { name: /2026 INSC 1188/i });
    await user.click(resultBtn);

    // 2. Node Inspector + Sparse indicator
    expect(await screen.findByText("Historical Law Indicator")).toBeInTheDocument();
    expect(screen.getByText(/Sparse neighbourhood: 2 node\(s\), 1 edge\(s\)/i)).toBeInTheDocument();

    // 3. Edge evidence inspection
    await user.click(screen.getByTestId("graph-edge-edge-1"));
    expect(await screen.findByText("Applied IPC Section 420.")).toBeInTheDocument();
    expect(screen.getAllByText("MIXED_EVIDENCE").length).toBeGreaterThanOrEqual(2);

    // 4. Progressive expansion -> Collapse branch
    await user.click(screen.getByRole("button", { name: "Expand Connected" }));
    expect(await screen.findByTestId("graph-node-prin:1")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Collapse Branch" }));
    await waitFor(() => {
      expect(screen.queryByTestId("graph-node-prin:1")).not.toBeInTheDocument();
    });

    // 5. Filter selection + Apply
    await user.click(screen.getByRole("button", { name: "VERIFIED_ONLY" }));
    await user.click(screen.getByRole("button", { name: "Apply Filters" }));
    await waitFor(() => {
      expect(mockedApi.getNeighborhood).toHaveBeenCalledWith(
        "j:1",
        expect.objectContaining({ verificationStatuses: ["VERIFIED_ONLY"] })
      );
    });
  });

  it("displays explicit error alert when API request fails", async () => {
    mockedApi.getHealth.mockRejectedValue(new Error("API error (503): Local backend unavailable"));
    render(<App />);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Local backend unavailable");
  });
});
