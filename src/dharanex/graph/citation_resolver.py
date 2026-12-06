"""DHARANEX Citation Extractor, Treatment Classifier & Graph Resolver (CITE-01, CITE-02)."""

from __future__ import annotations

import re
import sqlite3
from typing import Dict, List, Optional

from dharanex.core.citation import normalize_citation
from dharanex.core.provenance import JudicialTreatmentType
from dharanex.graph.engine import KnowledgeGraphEngine
from dharanex.graph.models import EdgeType, GraphEdge

_RE_JUDICIAL_CITE = re.compile(
    r"\b\d{4}\s+INSC\s+\d+\b|\b\d{4}:[A-Za-z0-9\-]+:\d+\b|\(\d{4}\)\s+\d+\s+S\.?C\.?C\.?\s+\d+|\bAIR\s+\d{4}\s+[A-Za-z]+\s+\d+\b|\[\d{4}\]\s+\d+\s+S\.?C\.?R\.?\s+\d+",
    re.IGNORECASE,
)
_RE_STATUTE_CITE = re.compile(
    r"Section\s+\d+[A-Z]?(?:\s*\([0-9a-zA-Z]+\))?\s+of\s+the\s+[A-Z][A-Za-z&\-\s]+Act,\s+\d{4}",
    re.IGNORECASE,
)


def classify_judicial_treatment(context_window: str) -> JudicialTreatmentType:
    """Rule-based judicial treatment classifier over surrounding citation context."""
    low = context_window.lower()
    if any(k in low for k in ("overruled", "overrule", "no longer good law", "per incuriam")):
        return JudicialTreatmentType.OVERRULED
    if any(k in low for k in ("distinguished", "distinguish", "inapplicable to the facts")):
        return JudicialTreatmentType.DISTINGUISHED
    if any(k in low for k in ("doubted", "doubtful", "requires reconsideration")):
        return JudicialTreatmentType.DOUBTED
    if any(k in low for k in ("affirmed", "affirming", "following", "followed", "relied upon", "approved")):
        return JudicialTreatmentType.AFFIRMED
    return JudicialTreatmentType.CITED_NEUTRAL


class CitationExtractor:
    """Extracts judicial & statutory citations from text and resolves them into graph_edges."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.graph = KnowledgeGraphEngine(conn)

    def extract_and_link(
        self,
        source_node_id: str,
        text: str,
        known_targets: Optional[Dict[str, str]] = None,
    ) -> List[GraphEdge]:
        """Extract citations from text, classify treatment, and persist resolved graph_edges."""
        targets_map = {k.upper(): v for k, v in (known_targets or {}).items()}
        # Also index normalized forms of known judicial citations
        norm_targets: Dict[str, str] = {}
        for raw_k, node_id in (known_targets or {}).items():
            norm_targets[raw_k.strip().upper()] = node_id
            norm = normalize_citation(raw_k)
            norm_targets[norm.citation_normalized.upper()] = node_id

        created_edges: List[GraphEdge] = []

        # 1. Judicial citations
        for m in _RE_JUDICIAL_CITE.finditer(text):
            raw_cite = m.group(0)
            norm_cite = normalize_citation(raw_cite).citation_normalized.upper()
            target_id = norm_targets.get(norm_cite) or targets_map.get(raw_cite.upper())
            if not target_id:
                continue

            start = max(0, m.start() - 100)
            end = min(len(text), m.end() + 100)
            treatment = classify_judicial_treatment(text[start:end])

            edge = GraphEdge(
                source_id=source_node_id,
                target_id=target_id,
                edge_type=EdgeType.CITES,
                treatment=treatment,
                properties={"raw_citation": raw_cite, "normalized_citation": norm_cite},
            )
            self.graph.upsert_edge(edge)
            created_edges.append(edge)

        # 2. Statutory section citations
        for m in _RE_STATUTE_CITE.finditer(text):
            raw_stat = m.group(0).strip()
            target_id = norm_targets.get(raw_stat.upper())
            if not target_id:
                continue

            edge = GraphEdge(
                source_id=source_node_id,
                target_id=target_id,
                edge_type=EdgeType.INTERPRETS,
                properties={"raw_citation": raw_stat},
            )
            self.graph.upsert_edge(edge)
            created_edges.append(edge)

        return created_edges
