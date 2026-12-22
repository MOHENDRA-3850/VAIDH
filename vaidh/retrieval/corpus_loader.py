"""Deterministic read-only loader and integrity verifier for the 244-doc legal corpus.

Loads `data/clean_corpus/documents.jsonl` joined with `data/clean_corpus/splits.jsonl`.
Never modifies, recleans, or omits any record. Ensures private client evidence
remains strictly outside the shared public corpus.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from typing import Any

from configs.settings import EXPECTED_CORPUS_RECORDS, EXPECTED_CORPUS_WORDS
from vaidh.utils.hashing import sha256_text
from vaidh.utils.paths import read_text_exact, resolve_data_path


@dataclass(frozen=True)
class CorpusDocument:
    """Single unmodified record from `data/clean_corpus/documents.jsonl`."""

    document_id: str
    case_family_id: str
    document_type: str  # 'judgment' | 'statutory_extract'
    title: str
    court: str | None
    decision_date: str | None
    year: int | None
    citations: tuple[str, ...]
    bench: tuple[str, ...]
    language: str
    text: str
    word_count: int
    text_sha256: str
    representation: str
    original_page_map_available: bool
    page_map: tuple[dict[str, Any], ...]
    metadata_status: str
    provenance: Any
    split: str
    scope: str = "public_corpus"
    matter_id: str | None = None


def _parse_year(decision_date: str | None) -> int | None:
    if not decision_date:
        return None
    prefix = str(decision_date)[:4]
    return int(prefix) if prefix.isdigit() else None


def _as_tuple(val: Any) -> tuple[str, ...]:
    if not val:
        return ()
    if isinstance(val, list):
        return tuple(str(x) for x in val)
    return (str(val),)


def load_full_corpus(
    *,
    strict_verify: bool = True,
) -> tuple[list[CorpusDocument], dict[str, Any]]:
    """Load all 244 public corpus records and return (documents, integrity_report)."""
    docs_path = resolve_data_path("data/clean_corpus/documents.jsonl")
    splits_path = resolve_data_path("data/clean_corpus/splits.jsonl")

    split_map: dict[str, str] = {}
    split_family_map: dict[str, str] = {}
    for line in read_text_exact(splits_path).splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        split_map[row["document_id"]] = row["split"]
        split_family_map[row["document_id"]] = row["case_family_id"]

    documents: list[CorpusDocument] = []
    seen_ids: set[str] = set()
    duplicate_ids: list[str] = []
    empty_docs: list[str] = []
    missing_splits: list[str] = []
    sha_mismatches: list[str] = []
    wc_mismatches: list[str] = []
    family_mismatches: list[str] = []

    raw_lines = [ln for ln in read_text_exact(docs_path).splitlines() if ln.strip()]
    for line in raw_lines:
        row = json.loads(line)
        doc_id = row["document_id"]
        if doc_id in seen_ids:
            duplicate_ids.append(doc_id)
            continue
        seen_ids.add(doc_id)

        text = row["text"]
        if not text or not text.strip():
            empty_docs.append(doc_id)

        wc = len(text.split())
        if wc != row.get("word_count"):
            wc_mismatches.append(doc_id)

        digest = sha256_text(text)
        if digest != row.get("text_sha256"):
            sha_mismatches.append(doc_id)

        split = split_map.get(doc_id)
        if split is None:
            missing_splits.append(doc_id)
            split = "unknown"
        elif split_family_map.get(doc_id) != row["case_family_id"]:
            family_mismatches.append(doc_id)

        page_map = tuple(row.get("page_map") or ())
        documents.append(
            CorpusDocument(
                document_id=doc_id,
                case_family_id=row["case_family_id"],
                document_type=row["document_type"],
                title=row["title"],
                court=row.get("court"),
                decision_date=row.get("decision_date"),
                year=_parse_year(row.get("decision_date")),
                citations=_as_tuple(row.get("citations")),
                bench=_as_tuple(row.get("bench")),
                language=row.get("language", "en"),
                text=text,
                word_count=wc,
                text_sha256=digest,
                representation=row.get("representation", ""),
                original_page_map_available=bool(row.get("original_page_map_available", False)),
                page_map=page_map,
                metadata_status=row.get("metadata_status", ""),
                provenance=row.get("provenance"),
                split=split,
                scope="public_corpus",
                matter_id=None,
            )
        )

    # Sort deterministically by document_id
    documents.sort(key=lambda d: d.document_id)

    total_words = sum(d.word_count for d in documents)
    type_counts = dict(sorted(Counter(d.document_type for d in documents).items()))
    words_by_type = dict(
        sorted(
            (t, sum(d.word_count for d in documents if d.document_type == t))
            for t in type_counts
        )
    )
    split_counts = dict(sorted(Counter(d.split for d in documents).items()))
    unique_families = len({d.case_family_id for d in documents})
    extra_split_ids = sorted(set(split_map.keys()) - seen_ids)
    private_records = [d.document_id for d in documents if d.matter_id is not None]

    report: dict[str, Any] = {
        "source_file": "data/clean_corpus/documents.jsonl",
        "splits_file": "data/clean_corpus/splits.jsonl",
        "word_count_rule": "len(document['text'].split())",
        "record_count": len(documents),
        "expected_record_count": EXPECTED_CORPUS_RECORDS,
        "total_words": total_words,
        "expected_total_words": EXPECTED_CORPUS_WORDS,
        "counts_by_type": type_counts,
        "words_by_type": words_by_type,
        "counts_by_split": split_counts,
        "unique_case_families": unique_families,
        "duplicate_ids": duplicate_ids,
        "empty_documents": empty_docs,
        "missing_splits": missing_splits,
        "extra_ids_in_splits": extra_split_ids,
        "case_family_mismatches": family_mismatches,
        "sha256_mismatches": sha_mismatches,
        "word_count_mismatches": wc_mismatches,
        "private_records_present": private_records,
        "null_court_count": sum(1 for d in documents if d.court is None),
        "null_decision_date_count": sum(1 for d in documents if d.decision_date is None),
        "date_range": {
            "min": min((d.decision_date for d in documents if d.decision_date), default=None),
            "max": max((d.decision_date for d in documents if d.decision_date), default=None),
        },
        "integrity_passed": (
            len(documents) == EXPECTED_CORPUS_RECORDS
            and total_words == EXPECTED_CORPUS_WORDS
            and type_counts.get("judgment") == 241
            and type_counts.get("statutory_extract") == 3
            and not duplicate_ids
            and not empty_docs
            and not missing_splits
            and not extra_split_ids
            and not family_mismatches
            and not sha_mismatches
            and not wc_mismatches
            and not private_records
        ),
    }

    if strict_verify and not report["integrity_passed"]:
        raise RuntimeError(f"Corpus integrity check failed: {json.dumps(report, indent=2)}")

    return documents, report
