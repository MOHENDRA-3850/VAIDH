"""Evidence-grounded extractive legal answer builder (zero paid APIs).

Requirements enforced:
- Every factual/legal statement is quoted/extracted verbatim from a retrieved chunk
  with exact document_id, offset_start, offset_end, source_type, and page_numbers.
- Distinguishes direct extracted evidence from relevance rationale/inference.
- Explicitly surfaces limiting/opposing cues when present in retrieved passages.
- Explicitly abstains when evidence overlap/support is insufficient.
- Never fabricates citations, case names, quotations, holdings, or judicial findings.
"""

from __future__ import annotations

import re
from typing import Any

from vaidh.retrieval.bm25_retriever import RetrievalHit, tokenize_legal

_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_LIMITING_CUES: tuple[str, ...] = (
    "however",
    "unless",
    "except",
    "subject to",
    "not always",
    "cannot",
    "does not",
    "only",
    "reasonable compensation",
    "coercion",
    "duress",
    "undue influence",
    "voluntary",
    "barred by limitation",
    "not necessarily",
    "provided that",
)
_ASSERTION_CUES: tuple[str, ...] = (
    "petitioner says",
    "respondent says",
    "appellant contended",
    "counsel submitted",
    "alleged",
    "it was argued",
)


def _split_sentences_with_offsets(text: str, base_offset: int) -> list[tuple[int, int, str]]:
    out: list[tuple[int, int, str]] = []
    cursor = 0
    for m in _SENT_SPLIT_RE.finditer(text):
        seg = text[cursor : m.start()]
        if seg.strip():
            lt = len(seg) - len(seg.lstrip())
            rt = len(seg) - len(seg.rstrip())
            s = cursor + lt
            e = m.start() - rt
            out.append((base_offset + s, base_offset + e, text[s:e]))
        cursor = m.end()
    if cursor < len(text) and text[cursor:].strip():
        seg = text[cursor:]
        lt = len(seg) - len(seg.lstrip())
        rt = len(seg) - len(seg.rstrip())
        s = cursor + lt
        e = len(text) - rt
        out.append((base_offset + s, base_offset + e, text[s:e]))
    return out


def build_evidence_answer(
    query: str,
    hits: list[RetrievalHit],
    *,
    max_sentences: int = 5,
    min_sentences: int = 3,
    min_term_coverage: float = 0.25,
) -> dict[str, Any]:
    """Produce a source-linked 3-5 sentence extractive answer (or honest abstention)."""
    q_tokens = set(tokenize_legal(query))
    if not q_tokens or not hits:
        return {
            "status": "insufficient_evidence",
            "query": query,
            "summary": "Insufficient evidence in the supplied sources to answer this question.",
            "statements": [],
            "limiting_evidence_found": False,
            "limitations": [
                "No matching passages were retrieved under the active scope/metadata filters."
            ],
        }

    candidates: list[dict[str, Any]] = []
    for hit in hits[:5]:
        c = hit.chunk
        sents = _split_sentences_with_offsets(c.text, c.offset_start)
        for s_start, s_end, s_text in sents:
            if len(s_text.split()) < 6:
                continue
            s_tokens = set(tokenize_legal(s_text))
            overlap = q_tokens & s_tokens
            coverage = len(overlap) / len(q_tokens)
            lower_s = s_text.lower()
            is_limiting = any(cue in lower_s for cue in _LIMITING_CUES)
            is_assertion = any(cue in lower_s for cue in _ASSERTION_CUES)
            score = (
                coverage * 2.0
                + (1.0 / (hit.rank + 1))
                + (0.35 if is_limiting and overlap else 0.0)
            )
            candidates.append(
                {
                    "score": score,
                    "coverage": coverage,
                    "matched_terms": sorted(overlap),
                    "document_id": c.document_id,
                    "title": c.title,
                    "source_type": c.document_type,
                    "decision_date": c.decision_date,
                    "court": c.court,
                    "chunk_id": c.chunk_id,
                    "page_numbers": list(c.page_numbers),
                    "offset_start": s_start,
                    "offset_end": s_end,
                    "text": s_text,
                    "evidence_kind": (
                        "party_assertion_reported_in_source"
                        if is_assertion
                        else "direct_source_extract"
                    ),
                    "is_limiting_or_qualifying": is_limiting,
                    "rank_in_retrieval": hit.rank,
                }
            )

    if not candidates or max(c["coverage"] for c in candidates) < min_term_coverage:
        return {
            "status": "insufficient_evidence",
            "query": query,
            "summary": (
                "Insufficient evidence in the supplied sources to answer this question reliably. "
                "The retrieved passages do not contain enough query-aligned text."
            ),
            "statements": [],
            "limiting_evidence_found": False,
            "limitations": [
                "Top retrieved sentences fell below the minimum lexical evidence-coverage threshold "
                f"({min_term_coverage:.2f})."
            ],
        }

    # Pick diverse top sentences, reserving one slot for a qualifying/limiting sentence if relevant
    candidates.sort(key=lambda x: (-x["score"], x["rank_in_retrieval"], x["offset_start"]))
    selected: list[dict[str, Any]] = []
    seen_texts: set[str] = set()
    docs_used: dict[str, int] = {}

    for cand in candidates:
        if len(selected) >= max_sentences - 1:
            break
        key = " ".join(cand["text"].lower().split())
        if key in seen_texts or docs_used.get(cand["document_id"], 0) >= 2:
            continue
        if cand["coverage"] < 0.15:
            continue
        selected.append(cand)
        seen_texts.add(key)
        docs_used[cand["document_id"]] = docs_used.get(cand["document_id"], 0) + 1

    # Try to ensure at least one limiting/opposing/qualifying statement when present
    if not any(s["is_limiting_or_qualifying"] for s in selected):
        for cand in candidates:
            if not cand["is_limiting_or_qualifying"] or cand["coverage"] < 0.15:
                continue
            key = " ".join(cand["text"].lower().split())
            if key not in seen_texts:
                selected.append(cand)
                seen_texts.add(key)
                break

    # Fill up to max_sentences (or at least min_sentences if available)
    if len(selected) < min_sentences or len(selected) < max_sentences:
        for cand in candidates:
            if len(selected) >= max_sentences:
                break
            key = " ".join(cand["text"].lower().split())
            if key in seen_texts or cand["coverage"] < 0.15:
                continue
            selected.append(cand)
            seen_texts.add(key)

    statements: list[dict[str, Any]] = []
    for idx, s in enumerate(selected, start=1):
        terms_str = ", ".join(s["matched_terms"][:6])
        page_note = f", PDF pp. {s['page_numbers']}" if s["page_numbers"] else " (text offsets only; no court PDF page map)"
        rationale = (
            f"Matches query terms [{terms_str}] in {s['source_type']} '{s['title']}'"
            f"{page_note}."
        )
        if s["is_limiting_or_qualifying"]:
            rationale += " Contains limiting/qualifying language relevant to exceptions or counter-arguments."
        statements.append(
            {
                "index": idx,
                "quote": s["text"],
                "document_id": s["document_id"],
                "title": s["title"],
                "source_type": s["source_type"],
                "court": s["court"],
                "decision_date": s["decision_date"],
                "chunk_id": s["chunk_id"],
                "page_numbers": s["page_numbers"],
                "offset_start": s["offset_start"],
                "offset_end": s["offset_end"],
                "evidence_kind": s["evidence_kind"],
                "is_limiting_or_qualifying": s["is_limiting_or_qualifying"],
                "matched_terms": s["matched_terms"],
                "relevance_explanation": rationale,
            }
        )

    summary_lines = [
        f"{st['quote']} [{st['document_id']}:{st['offset_start']}-{st['offset_end']}]"
        for st in statements
    ]
    return {
        "status": "grounded_extract" if len(statements) >= min_sentences else "partial_evidence",
        "query": query,
        "summary": " ".join(summary_lines),
        "statements": statements,
        "limiting_evidence_found": any(st["is_limiting_or_qualifying"] for st in statements),
        "inference_notice": (
            "All quoted sentences are direct source extracts (`direct_source_extract` or "
            "`party_assertion_reported_in_source`). Relevance explanations are automated "
            "lexical-overlap inferences — not independent legal advice or court holdings."
        ),
        "limitations": [
            "Extractive synthesis uses no external LLM API; verify full paragraph context via offsets.",
            "Corpus text is historical supplied source text, not certified current law.",
        ],
    }
