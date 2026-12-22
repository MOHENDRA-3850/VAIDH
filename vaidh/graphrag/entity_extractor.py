"""Source-grounded entity extraction and careful canonical normalization for GraphRAG.

Entity types:
- LegalCase, Court, Judge, Statute, StatutorySection, LegalPrinciple, Party, LegalIssue, Date

Guarantees:
- Preserves original surface mentions, document_id, and exact character offsets.
- Careful disambiguation: distinct cases sharing a party name (e.g., ONGC vs Saw Pipes Ltd [2003]
  vs State of Gujarat vs Saw Pipes Ltd [2023]) stay separate canonical LegalCase nodes.
- Never invents entities absent from source text or supplied metadata.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from vaidh.retrieval.corpus_loader import CorpusDocument

# Canonical statutes (ID -> (display_name, regex))
CANONICAL_STATUTES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("statute:contract-act-1872", "Indian Contract Act, 1872", re.compile(r"\b(?:Indian\s+)?Contract\s+Act(?:,?\s*1872)?\b", re.IGNORECASE)),
    ("statute:arbitration-act-1996", "Arbitration and Conciliation Act, 1996", re.compile(r"\bArbitration\s+(?:and\s+Conciliation\s+)?Act(?:,?\s*1996)?\b", re.IGNORECASE)),
    ("statute:limitation-act-1963", "Limitation Act, 1963", re.compile(r"\bLimitation\s+Act(?:,?\s*1963)?\b", re.IGNORECASE)),
)

# Canonical statutory sections grounded to exact statute context
CANONICAL_SECTIONS: tuple[tuple[str, str, str, re.Pattern[str]], ...] = (
    ("section:ICA-1872-S56", "Section 56 (Contract Act)", "statute:contract-act-1872", re.compile(r"\b(?:Section|Sec\.?)\s*56\b", re.IGNORECASE)),
    ("section:ICA-1872-S73", "Section 73 (Contract Act)", "statute:contract-act-1872", re.compile(r"\b(?:Section|Sec\.?)\s*73\b", re.IGNORECASE)),
    ("section:ICA-1872-S74", "Section 74 (Contract Act)", "statute:contract-act-1872", re.compile(r"\b(?:Section|Sec\.?)\s*74\b", re.IGNORECASE)),
    ("section:ICA-1872-S75", "Section 75 (Contract Act)", "statute:contract-act-1872", re.compile(r"\b(?:Section|Sec\.?)\s*75\b", re.IGNORECASE)),
    ("section:ACA-1996-S11", "Section 11 (Arbitration Act)", "statute:arbitration-act-1996", re.compile(r"\b(?:Section|Sec\.?)\s*11(?:\(\d+\))?\b", re.IGNORECASE)),
    ("section:LA-1963-ART137", "Article 137 (Limitation Act)", "statute:limitation-act-1963", re.compile(r"\bArticle\s*137\b", re.IGNORECASE)),
)

# Legal issues / principles grounded to exact phrase matches
ISSUE_PATTERNS: tuple[tuple[str, str, str, re.Pattern[str]], ...] = (
    ("issue:penalty-liquidated-damages", "Penalty & Liquidated Damages", "LegalIssue", re.compile(r"\b(?:liquidated\s+damages|genuine\s+pre-estimate|stipulation\s+by\s+way\s+of\s+penalty)\b", re.IGNORECASE)),
    ("issue:no-dues-full-settlement", "Disputed No-Dues / Full & Final Settlement", "LegalIssue", re.compile(r"\b(?:no[- ]dues\s+certificate|no[- ]claim\s+certificate|full\s+and\s+final\s+settlement|accord\s+and\s+satisfaction)\b", re.IGNORECASE)),
    ("issue:impossibility-frustration", "Impossibility / Frustration of Contract", "LegalIssue", re.compile(r"\b(?:doctrine\s+of\s+frustration|impossibility\s+of\s+performance|physical\s+impossibility)\b", re.IGNORECASE)),
    ("issue:time-barred-limitation", "Time-Barred Claims & Limitation", "LegalIssue", re.compile(r"\b(?:ex\s+facie\s+time[- ]barred|barred\s+by\s+limitation|period\s+of\s+limitation)\b", re.IGNORECASE)),
    ("issue:arbitration-dispute-existence", "Existence of Arbitrable Dispute", "LegalIssue", re.compile(r"\b(?:dispute\s+arises?|assertion\s+of\s+a\s+claim|reference\s+to\s+arbitration)\b", re.IGNORECASE)),
    ("principle:reasonable-compensation", "Reasonable Compensation Principle", "LegalPrinciple", re.compile(r"\breasonable\s+compensation\b", re.IGNORECASE)),
    ("principle:proof-of-actual-loss", "Proof of Actual Loss", "LegalPrinciple", re.compile(r"\b(?:proof\s+of\s+loss|legal\s+injury|actual\s+loss|loss\s+cannot\s+be\s+proved)\b", re.IGNORECASE)),
    ("principle:duress-coercion", "Coercion / Undue Influence in Release", "LegalPrinciple", re.compile(r"\b(?:coercion|undue\s+influence|duress|economic\s+duress)\b", re.IGNORECASE)),
)


@dataclass
class GraphEntity:
    """Canonical entity node retaining all observed source mentions & offsets."""

    entity_id: str
    entity_type: str
    canonical_name: str
    metadata: dict[str, Any] = field(default_factory=dict)
    mentions: list[dict[str, Any]] = field(default_factory=list)

    def add_mention(
        self,
        *,
        document_id: str,
        surface_text: str,
        offset_start: int | None,
        offset_end: int | None,
        source_field: str = "text",
    ) -> None:
        key = (document_id, offset_start, offset_end, source_field)
        if any(
            (m["document_id"], m["offset_start"], m["offset_end"], m["source_field"]) == key
            for m in self.mentions
        ):
            return
        self.mentions.append(
            {
                "document_id": document_id,
                "surface_text": surface_text,
                "offset_start": offset_start,
                "offset_end": offset_end,
                "source_field": source_field,
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "entity_type": self.entity_type,
            "canonical_name": self.canonical_name,
            "metadata": self.metadata,
            "mention_count": len(self.mentions),
            "sample_mentions": self.mentions[:5],
        }


def normalize_party_name(name: str) -> str:
    """Normalize party display string cautiously without stripping distinctive tokens."""
    cleaned = re.sub(r"\s+", " ", name).strip(" ,.;")
    cleaned = re.sub(r"\b(?:M/S\.?|Messrs\.?)\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*&\s*Anr\.?$|\s*&\s*Ors\.?$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip(" ,.;")


def slugify_id(prefix: str, text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return f"{prefix}:{slug[:64]}"


def _split_bench_judges(bench: tuple[str, ...]) -> list[str]:
    judges: list[str] = []
    for entry in bench:
        for part in entry.split(","):
            name = re.sub(r"\s+", " ", part).strip(" .")
            if name:
                judges.append(name)
    return judges


def _split_parties_from_title(title: str) -> list[str]:
    parts = re.split(r"\s+(?:vs\.?|v\.)\s+", title, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) != 2:
        return []
    return [normalize_party_name(parts[0]), normalize_party_name(parts[1])]


def extract_graph_entities(documents: list[CorpusDocument]) -> dict[str, GraphEntity]:
    """Extract canonical, provenance-backed entities from the selected public corpus."""
    entities: dict[str, GraphEntity] = {}

    def get_or_create(eid: str, etype: str, name: str, **meta: Any) -> GraphEntity:
        if eid not in entities:
            entities[eid] = GraphEntity(entity_id=eid, entity_type=etype, canonical_name=name, metadata=dict(meta))
        return entities[eid]

    # Seed statute extract document nodes
    statute_doc_to_id = {
        "statute-contract-extract": "statute:contract-act-1872",
        "statute-arbitration-extract": "statute:arbitration-act-1996",
        "statute-limitation-extract": "statute:limitation-act-1963",
    }

    for doc in documents:
        if doc.matter_id is not None or doc.scope != "public_corpus":
            raise PermissionError(f"Non-public record rejected from entity extraction: {doc.document_id}")

        if doc.document_type == "judgment":
            case_id = f"case:{doc.document_id}"
            case_ent = get_or_create(
                case_id,
                "LegalCase",
                doc.title,
                document_id=doc.document_id,
                case_family_id=doc.case_family_id,
                decision_date=doc.decision_date,
                court=doc.court,
                split=doc.split,
            )
            case_ent.add_mention(
                document_id=doc.document_id,
                surface_text=doc.title,
                offset_start=None,
                offset_end=None,
                source_field="metadata.title",
            )

            # Court node
            if doc.court:
                court_id = slugify_id("court", doc.court)
                c_ent = get_or_create(court_id, "Court", doc.court)
                c_ent.add_mention(
                    document_id=doc.document_id,
                    surface_text=doc.court,
                    offset_start=None,
                    offset_end=None,
                    source_field="metadata.court",
                )

            # Decision date node
            if doc.decision_date:
                date_id = f"date:{doc.decision_date}"
                d_ent = get_or_create(date_id, "Date", doc.decision_date)
                d_ent.add_mention(
                    document_id=doc.document_id,
                    surface_text=doc.decision_date,
                    offset_start=None,
                    offset_end=None,
                    source_field="metadata.decision_date",
                )

            # Judges from metadata bench
            for judge_name in _split_bench_judges(doc.bench):
                jid = slugify_id("judge", judge_name)
                j_ent = get_or_create(jid, "Judge", judge_name)
                j_ent.add_mention(
                    document_id=doc.document_id,
                    surface_text=judge_name,
                    offset_start=None,
                    offset_end=None,
                    source_field="metadata.bench",
                )

            # Parties from judgment title
            for party_name in _split_parties_from_title(doc.title):
                if len(party_name) >= 3:
                    pid = slugify_id("party", party_name)
                    p_ent = get_or_create(pid, "Party", party_name)
                    p_ent.add_mention(
                        document_id=doc.document_id,
                        surface_text=party_name,
                        offset_start=None,
                        offset_end=None,
                        source_field="metadata.title",
                    )

        elif doc.document_type == "statutory_extract":
            sid = statute_doc_to_id.get(doc.document_id, f"statute:{doc.document_id}")
            s_ent = get_or_create(
                sid,
                "Statute",
                doc.title,
                document_id=doc.document_id,
                page_map=list(doc.page_map),
                decision_date=None,
                court=None,
            )
            s_ent.add_mention(
                document_id=doc.document_id,
                surface_text=doc.title,
                offset_start=None,
                offset_end=None,
                source_field="metadata.title",
            )
            # Explicit numbered section headings in statutory extract
            if doc.document_id == "statute-contract-extract":
                for sec_num in ("73", "74", "75"):
                    m = re.search(rf"(?m)^\s*{sec_num}\.\s*[^\n—]+", doc.text)
                    if m:
                        sec_id = f"section:ICA-1872-S{sec_num}"
                        sec_ent = get_or_create(
                            sec_id,
                            "StatutorySection",
                            f"Section {sec_num} (Contract Act)",
                            statute_id=sid,
                            document_id=doc.document_id,
                        )
                        sec_ent.add_mention(
                            document_id=doc.document_id,
                            surface_text=m.group(0).strip(),
                            offset_start=m.start(),
                            offset_end=m.end(),
                            source_field="text",
                        )

        # Text-level mentions (first 3 hits per doc per canonical entity for clean provenance)
        for sid, sname, pat in CANONICAL_STATUTES:
            for m in list(pat.finditer(doc.text))[:3]:
                st_ent = get_or_create(sid, "Statute", sname)
                st_ent.add_mention(
                    document_id=doc.document_id,
                    surface_text=m.group(0),
                    offset_start=m.start(),
                    offset_end=m.end(),
                    source_field="text",
                )

        for sec_id, sec_name, parent_stat, pat in CANONICAL_SECTIONS:
            hits = list(pat.finditer(doc.text))[:3]
            if not hits:
                continue
            # Avoid false cross-statute section labeling (e.g., "Section 11" inside Contract Act)
            if doc.document_id == "statute-contract-extract" and not sec_id.startswith("section:ICA"):
                continue
            if doc.document_id == "statute-arbitration-extract" and not sec_id.startswith("section:ACA"):
                continue
            if doc.document_id == "statute-limitation-extract" and not sec_id.startswith("section:LA"):
                continue
            sec_ent = get_or_create(sec_id, "StatutorySection", sec_name, statute_id=parent_stat)
            for m in hits:
                sec_ent.add_mention(
                    document_id=doc.document_id,
                    surface_text=m.group(0),
                    offset_start=m.start(),
                    offset_end=m.end(),
                    source_field="text",
                )

        for iss_id, iss_name, iss_type, pat in ISSUE_PATTERNS:
            for m in list(pat.finditer(doc.text))[:3]:
                ent = get_or_create(iss_id, iss_type, iss_name)
                ent.add_mention(
                    document_id=doc.document_id,
                    surface_text=m.group(0),
                    offset_start=m.start(),
                    offset_end=m.end(),
                    source_field="text",
                )

    return entities
