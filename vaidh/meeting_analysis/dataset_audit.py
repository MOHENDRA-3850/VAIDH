"""Read-only dataset audit for the 80/10/10 meeting semantic-role corpus."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from vaidh.utils.hashing import sha256_text
from vaidh.utils.paths import read_text_exact, resolve_data_path


def load_label_schema() -> tuple[list[dict[str, Any]], dict[str, int], dict[int, str]]:
    """Load exact 12-class fixed label schema from data/meetings/label_schema.json."""
    schema_path = resolve_data_path("data/meetings/label_schema.json")
    raw = json.loads(read_text_exact(schema_path))
    labels = sorted(raw["labels"], key=lambda x: int(x["id"]))
    name_to_id = {x["name"]: int(x["id"]) for x in labels}
    id_to_name = {int(x["id"]): x["name"] for x in labels}
    if len(labels) != 12:
        raise ValueError(f"Expected 12 semantic roles, got {len(labels)}")
    return labels, name_to_id, id_to_name


def audit_meeting_dataset() -> dict[str, Any]:
    """Verify counts, splits, offsets, hashes, overlap, and malformed annotations."""
    m_dir = resolve_data_path("data/meetings")
    labels, name_to_id, _ = load_label_schema()

    split_records: dict[str, list[dict[str, Any]]] = {}
    meeting_ids_by_split: dict[str, set[str]] = {}
    label_dist: dict[str, dict[str, int]] = {}
    offset_errors: list[dict[str, Any]] = []
    sha_errors: list[str] = []
    malformed_spans: list[dict[str, Any]] = []
    overlapping_spans_count = 0

    for sp in ("train", "dev", "public_eval"):
        rows = [
            json.loads(ln)
            for ln in read_text_exact(m_dir / f"{sp}.jsonl").splitlines()
            if ln.strip()
        ]
        split_records[sp] = rows
        meeting_ids_by_split[sp] = {r["meeting_id"] for r in rows}
        counts: Counter[str] = Counter()

        for rec in rows:
            # Resolve source transcript strictly relative to workspace/data root
            src_rel = rec["source_file"]
            txt = read_text_exact(resolve_data_path(src_rel))
            if sha256_text(txt) != rec["source_sha256"]:
                sha_errors.append(rec["meeting_id"])

            prev_end = -1
            spans_sorted = sorted(rec["spans"], key=lambda s: (int(s["offset_start"]), int(s["offset_end"])))
            for span in spans_sorted:
                s_idx = int(span["offset_start"])
                e_idx = int(span["offset_end"])
                lbl = span.get("label")
                if lbl not in name_to_id or not span.get("text"):
                    malformed_spans.append({"meeting_id": rec["meeting_id"], "span_id": span.get("span_id")})
                    continue
                if s_idx < 0 or e_idx > len(txt) or txt[s_idx:e_idx] != span["text"]:
                    offset_errors.append({
                        "meeting_id": rec["meeting_id"],
                        "span_id": span.get("span_id"),
                        "offset_start": s_idx,
                        "offset_end": e_idx,
                    })
                if s_idx < prev_end:
                    overlapping_spans_count += 1
                prev_end = max(prev_end, e_idx)
                counts[lbl] += 1

        label_dist[sp] = {lbl["name"]: counts.get(lbl["name"], 0) for lbl in labels}

    # Check meeting-level leakage between splits
    overlaps = {
        "train_dev": sorted(meeting_ids_by_split["train"] & meeting_ids_by_split["dev"]),
        "train_public_eval": sorted(meeting_ids_by_split["train"] & meeting_ids_by_split["public_eval"]),
        "dev_public_eval": sorted(meeting_ids_by_split["dev"] & meeting_ids_by_split["public_eval"]),
    }

    total_meetings = sum(len(v) for v in split_records.values())
    total_spans = sum(sum(r_dist.values()) for r_dist in label_dist.values())

    # Identify Client A private meeting split location (preserve assignment split!)
    client_a_split = None
    for sp, rows in split_records.items():
        if any(r["meeting_id"] == "matter-a-meeting" for r in rows):
            client_a_split = sp

    return {
        "total_meetings": total_meetings,
        "meeting_counts_by_split": {sp: len(split_records[sp]) for sp in ("train", "dev", "public_eval")},
        "span_counts_by_split": {sp: sum(label_dist[sp].values()) for sp in ("train", "dev", "public_eval")},
        "total_spans": total_spans,
        "num_classes": len(labels),
        "labels": labels,
        "label_distribution_by_split": label_dist,
        "meeting_overlap_between_splits": overlaps,
        "offset_errors": offset_errors,
        "sha256_errors": sha_errors,
        "malformed_spans": malformed_spans,
        "overlapping_spans_count": overlapping_spans_count,
        "client_a_meeting_id": "matter-a-meeting",
        "client_a_meeting_split": client_a_split,
        "audit_passed": (
            total_meetings == 100
            and len(split_records["train"]) == 80
            and len(split_records["dev"]) == 10
            and len(split_records["public_eval"]) == 10
            and len(labels) == 12
            and not any(overlaps.values())
            and not offset_errors
            and not sha_errors
            and not malformed_spans
        ),
    }
