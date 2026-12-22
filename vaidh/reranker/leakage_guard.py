"""Strict anti-leakage guard for Task 3 supervised reranker training & validation.

Explicitly blocks:
1. Any document whose split != 'train' (excludes dev, public_eval, shared_public_reference).
2. `sc-a2ed0c333c005b26` (M/S. Kailash Nath Associates vs DDA — quotes verbatim Q02/Q03
   prefixes and mentions Fateh Chand, Maula Bux, and Saw Pipes, discovered in Stage 00).
3. `sc-74f1b1c23655d62b` (State of Gujarat vs M/S. Saw Pipes Ltd — corporate name collision).
4. Any passage sharing a normalized 80-character substring with any reference passage
   in `data/evaluation/retrieval_reference_passages.jsonl`.
5. Any `case_family_id` overlap between training and validation splits.
"""

from __future__ import annotations

import json
import re
from typing import Any

from vaidh.utils.paths import read_text_exact, resolve_data_path

# Document IDs explicitly excluded from reranker training/validation despite split=='train'
EXPLICIT_BLACKLIST_DOC_IDS: frozenset[str] = frozenset(
    {
        "sc-a2ed0c333c005b26",  # Kailash Nath Associates vs DDA (verbatim Q02/Q03 quotes)
        "sc-74f1b1c23655d62b",  # State of Gujarat vs Saw Pipes Ltd (corporate name collision)
    }
)


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def load_public_reference_ngrams(window: int = 80, stride: int = 20) -> tuple[set[str], set[str]]:
    """Return (public_ref_doc_ids, normalized_80char_substrings) from Q01-Q10 refs."""
    ref_path = resolve_data_path("data/evaluation/retrieval_reference_passages.jsonl")
    ref_docs: set[str] = set()
    substrings: set[str] = set()
    for line in read_text_exact(ref_path).splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        for p in row["relevant_passages"]:
            ref_docs.add(p["document_id"])
            norm = _norm_ws(p["exact_text"])
            if len(norm) >= window:
                for i in range(0, len(norm) - window + 1, stride):
                    substrings.add(norm[i : i + window])
            elif len(norm) >= 40:
                substrings.add(norm)
    return ref_docs, substrings


def check_pair_for_leakage(
    *,
    document_id: str,
    split: str,
    passage_text: str,
    ref_docs: set[str],
    ref_substrings: set[str],
    window: int = 80,
) -> tuple[bool, str | None]:
    """Return (is_safe, violation_reason_or_none)."""
    if split != "train":
        return False, f"non_train_split:{split}"
    if document_id in EXPLICIT_BLACKLIST_DOC_IDS:
        return False, f"explicit_blacklist:{document_id}"
    if document_id in ref_docs:
        return False, f"public_reference_doc:{document_id}"

    norm = _norm_ws(passage_text)
    if len(norm) >= 40:
        for ref_ng in ref_substrings:
            if ref_ng in norm:
                return False, "overlaps_public_reference_quote_80char"
    return True, None


def assert_no_leakage(
    pairs: list[dict[str, Any]],
    *,
    split_map: dict[str, str],
) -> dict[str, Any]:
    """Hard-assert zero leakage across an entire list of reranker pairs."""
    ref_docs, ref_substrings = load_public_reference_ngrams()
    violations: list[dict[str, Any]] = []
    for row in pairs:
        did = row["document_id"]
        sp = split_map.get(did, "unknown")
        ok, reason = check_pair_for_leakage(
            document_id=did,
            split=sp,
            passage_text=row["passage"],
            ref_docs=ref_docs,
            ref_substrings=ref_substrings,
        )
        if not ok:
            violations.append(
                {
                    "row_id": row.get("row_id"),
                    "question_id": row.get("question_id"),
                    "document_id": did,
                    "reason": reason,
                }
            )
    if violations:
        raise AssertionError(
            f"Anti-leakage guard blocked {len(violations)} pair(s): {violations[:5]}"
        )
    return {
        "checked_pairs": len(pairs),
        "violations": 0,
        "explicit_blacklist_doc_ids": sorted(EXPLICIT_BLACKLIST_DOC_IDS),
        "public_reference_docs_blocked": len(ref_docs),
        "public_reference_80char_windows_checked": len(ref_substrings),
    }


def assert_disjoint_family_splits(
    train_pairs: list[dict[str, Any]],
    val_pairs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Verify train and validation splits share zero case_family_id and zero question_id."""
    train_fams = {r["origin_case_family_id"] for r in train_pairs}
    val_fams = {r["origin_case_family_id"] for r in val_pairs}
    train_qs = {r["question_id"] for r in train_pairs}
    val_qs = {r["question_id"] for r in val_pairs}

    fam_overlap = sorted(train_fams & val_fams)
    q_overlap = sorted(train_qs & val_qs)
    if fam_overlap or q_overlap:
        raise AssertionError(
            f"Train/Val leakage detected: family_overlap={fam_overlap}, question_overlap={q_overlap}"
        )
    return {
        "train_families": sorted(train_fams),
        "val_families": sorted(val_fams),
        "train_questions": len(train_qs),
        "val_questions": len(val_qs),
        "family_overlap": [],
        "question_overlap": [],
    }
