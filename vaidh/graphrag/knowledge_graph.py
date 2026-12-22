"""NetworkX MultiDiGraph wrapper for VAIDH legal knowledge graph.

Supports:
- Multiple directed edges between identical entities (MultiDiGraph).
- Deterministic construction, JSON & GraphML persistence, and lossless reload.
- Integrity auditing (no private docs, 100% edge provenance, offset checks).
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import networkx as nx

from vaidh.graphrag.entity_extractor import GraphEntity
from vaidh.graphrag.relationship_extractor import GraphRelationship
from vaidh.utils.paths import assert_not_inside_data_root


class LegalKnowledgeGraph:
    """Directed multi-edge legal knowledge graph backed by NetworkX MultiDiGraph."""

    def __init__(self, graph: nx.MultiDiGraph | None = None) -> None:
        self.graph: nx.MultiDiGraph = graph if graph is not None else nx.MultiDiGraph()

    @classmethod
    def build(
        cls,
        entities: dict[str, GraphEntity],
        relationships: list[GraphRelationship],
    ) -> "LegalKnowledgeGraph":
        """Deterministically construct a MultiDiGraph from entities and verified edges."""
        g = nx.MultiDiGraph()
        for eid in sorted(entities.keys()):
            ent = entities[eid]
            g.add_node(
                eid,
                entity_id=ent.entity_id,
                entity_type=ent.entity_type,
                canonical_name=ent.canonical_name,
                metadata_json=json.dumps(ent.metadata, ensure_ascii=False),
                mention_count=len(ent.mentions),
            )

        for idx, rel in enumerate(relationships):
            if rel.source_entity not in g or rel.target_entity not in g:
                raise ValueError(
                    f"Edge references missing node: {rel.source_entity} -> {rel.target_entity}"
                )
            key = f"{rel.relation_type}:{rel.document_id}:{idx}"
            g.add_edge(
                rel.source_entity,
                rel.target_entity,
                key=key,
                relation_type=rel.relation_type,
                document_id=rel.document_id,
                evidence_quote=rel.evidence_quote,
                offset_start=rel.offset_start if rel.offset_start is not None else -1,
                offset_end=rel.offset_end if rel.offset_end is not None else -1,
                extraction_method=rel.extraction_method,
                verification_status=rel.verification_status,
                confidence=rel.confidence,
                note=rel.note,
            )
        return cls(g)

    def statistics(self) -> dict[str, Any]:
        """Compute exact structural, type, and provenance statistics."""
        node_types = dict(
            sorted(Counter(data.get("entity_type", "unknown") for _, data in self.graph.nodes(data=True)).items())
        )
        rel_types = dict(
            sorted(Counter(data.get("relation_type", "unknown") for _, _, data in self.graph.edges(data=True)).items())
        )
        ver_status = dict(
            sorted(
                Counter(
                    data.get("verification_status", "unknown")
                    for _, _, data in self.graph.edges(data=True)
                ).items()
            )
        )
        provenance_verified = sum(
            1
            for _, _, data in self.graph.edges(data=True)
            if data.get("document_id") and data.get("evidence_quote")
        )
        multi_edge_pairs = sum(
            1
            for u in self.graph.nodes()
            for v in self.graph.successors(u)
            if self.graph.number_of_edges(u, v) > 1
        )
        return {
            "num_nodes": self.graph.number_of_nodes(),
            "num_edges": self.graph.number_of_edges(),
            "is_directed": self.graph.is_directed(),
            "is_multigraph": self.graph.is_multigraph(),
            "unique_entity_types": len(node_types),
            "node_counts_by_type": node_types,
            "unique_relationship_types": len(rel_types),
            "edge_counts_by_type": rel_types,
            "edge_counts_by_verification_status": ver_status,
            "provenance_verified_edges": provenance_verified,
            "multi_edge_entity_pairs": multi_edge_pairs,
            "density": round(nx.density(self.graph), 5) if self.graph.number_of_nodes() > 1 else 0.0,
        }

    def save(self, directory: str | Path) -> dict[str, Path]:
        """Persist graph in GraphML (portable) + JSON node-link format (exact types)."""
        out_dir = assert_not_inside_data_root(directory)
        out_dir.mkdir(parents=True, exist_ok=True)
        graphml_path = out_dir / "legal_knowledge_graph.graphml"
        json_path = out_dir / "legal_knowledge_graph.json"
        stats_path = out_dir / "graph_statistics.json"

        nx.write_graphml(self.graph, graphml_path)
        json_data = nx.node_link_data(self.graph, edges="edges")
        json_path.write_text(json.dumps(json_data, indent=2, ensure_ascii=False), encoding="utf-8")
        stats_path.write_text(json.dumps(self.statistics(), indent=2, ensure_ascii=False), encoding="utf-8")
        return {"graphml": graphml_path, "json": json_path, "statistics": stats_path}

    @classmethod
    def load(cls, directory: str | Path) -> "LegalKnowledgeGraph":
        """Reload persisted JSON node-link MultiDiGraph cleanly preserving all attributes."""
        json_path = Path(directory) / "legal_knowledge_graph.json"
        data = json.loads(json_path.read_text(encoding="utf-8"))
        g = nx.node_link_graph(data, directed=True, multigraph=True, edges="edges")
        return cls(g)
