# Phase 7: Interactive Legal Knowledge Graph Explorer & Frontend - Research

**Researched:** 2026-12-06  
**Domain:** Force-Directed Graph Visualization, Local FastAPI Architecture, Offline React SPA Packaging  
**Confidence:** HIGH  

---

## 1. Dependency Evaluation: `react-force-graph-2d` (Requirement 7)

Before committing to `react-force-graph-2d`, it was evaluated across compatibility, maintenance, licensing, and performance:

| Criterion | Finding | Verdict |
|-----------|---------|---------|
| **License** | **MIT License** | Permissive; safe for commercial and open-source use without copyleft restrictions. |
| **Maintenance** | Actively maintained by Vasco Asturiano (`vasturiano`), >1M weekly npm downloads, built atop `force-graph` and `d3-force`. | Mature and battle-tested; single primary maintainer means we pin a tested version in `package-lock.json`. |
| **React Compatibility** | Fully compatible with **React 18** (`react@^18.3.1`). React 19 can trigger peer-dependency warnings on wrapper libraries. | Pin **React 18.3.x** + **TypeScript** + **Vite** SPA (client-side only, no SSR). |
| **Performance & Hardware Fit** | Renders via **HTML5 2D Canvas** (`d3-force` physics), avoiding Three.js/WebGL driver overhead on Windows 11 with 2 GB VRAM MX450. Supports custom `nodeCanvasObject` and `linkCanvasObject` callbacks for distinct node colors, degree-based sizing, dashed/dotted unverified edge styles, and hit-testing. | Optimal fit for bounded progressive subgraphs (50–500 visible nodes). |
| **Offline Operation** | Bundled into static JS/CSS assets by `vite build` (`frontend/dist/`). Zero external CDNs or runtime network calls. | 100% compliant with DHARANEX air-gapped requirements. |

---

## 2. Backend & Schema Architecture

1. **Extended `NodeType` (`src/dharanex/graph/models.py`):**
   - Existing: `COURT`, `JUDGE`, `JUDGMENT`, `ACT`, `SECTION`, `AMENDMENT`, `PARTY`
   - Added: `JURISDICTION`, `SUBSECTION`, `LEGAL_PRINCIPLE`, `LEGAL_ISSUE`, `PARAGRAPH`
2. **Extended `EdgeType` (`src/dharanex/graph/models.py`):**
   - Existing: `DECIDED_BY`, `CITES`, `AMENDS`, `REPEALS`, `INTERPRETS`, `PART_OF`
   - Added: `FOLLOWS`, `APPLIES`, `DISTINGUISHES`, `OVERRULES`, `REVERSES`, `AFFIRMS`, `SUPPORTS`, `CONTRADICTS`, `CONTAINS`, `RAISES`
3. **Separate 1:N `edge_evidence` Table (`src/dharanex/storage/schema.sql`):**
   - Linked via `FOREIGN KEY (edge_id) REFERENCES graph_edges(id) ON DELETE CASCADE`.
   - Captures `source_paragraph`, `relevant_passage`, `extraction_method`, `extractor_version`, `confidence`, `verification_status` (`VERIFIED`, `UNVERIFIED_AI`, `AMBIGUOUS`, `AWAITING_REVIEW`), `applicable_date`, `jurisdiction`, and `source_sha256`.
4. **Bounded Neighbourhood Queries (`KnowledgeGraphEngine`):**
   - `get_neighborhood(node_id, depth=1, limit=100, node_types=..., edge_types=..., jurisdiction=..., court=..., date_from=..., date_to=..., verification_statuses=...)` with hard upper caps (`depth <= 3`, `limit <= 200`) and aggregated evidence counts + worst-case/primary verification status per edge.
5. **Localhost-Only FastAPI (`src/dharanex/api/`):**
   - `FastAPI` (`0.163.0` installed) + `uvicorn` (`0.54.0` installed) bound strictly to `127.0.0.1` (default port `8765`).
   - Serves `/api/*` JSON endpoints and, when `frontend/dist/` exists, mounts static assets locally for single-command offline launch.
