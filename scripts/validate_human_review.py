"""Read-only validator for `manual_review_working_copy.csv`.

Enforces:
1. Original immutable columns match `manual_review_sheet.csv` verbatim.
2. `full_passage_text` matches `all_pairs.jsonl` verbatim (no truncation/edits).
3. `reviewer_decision` is strictly one of: RELEVANT, NOT_RELEVANT, NEEDS_DISCUSSION.
4. `reviewer_confirmed` is strictly one of: TRUE, FALSE.
5. Incomplete confirmation fields (blank or invalid) are rejected.
6. Overrides (`RELEVANT` on proposed `0`, or `NOT_RELEVANT` on proposed `1`) and
   `NEEDS_DISCUSSION` entries MUST include non-empty `reviewer_notes`.
7. Never modifies any CSV or marks any row as reviewed automatically.

Usage:
  .\\.venv\\Scripts\\python.exe scripts/validate_human_review.py
  .\\.venv\\Scripts\\python.exe scripts/validate_human_review.py --check-min-60
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR

DATASET_DIR = ARTIFACTS_DIR / "stage05" / "dataset"
DEFAULT_ORIG_CSV = DATASET_DIR / "manual_review_sheet.csv"
DEFAULT_ALL_PAIRS = DATASET_DIR / "all_pairs.jsonl"
DEFAULT_WORKING_CSV = DATASET_DIR / "manual_review_working_copy.csv"

VALID_DECISIONS: frozenset[str] = frozenset({"RELEVANT", "NOT_RELEVANT", "NEEDS_DISCUSSION"})
VALID_CONFIRMED: frozenset[str] = frozenset({"TRUE", "FALSE"})

IMMUTABLE_COLS: tuple[str, ...] = (
    "row_id",
    "question_id",
    "split_role",
    "pair_kind",
    "proposed_label",
    "question",
    "document_id",
    "case_family_id",
    "offset_start",
    "offset_end",
    "verification_method",
)

REQUIRED_EDITABLE_COLS: tuple[str, ...] = (
    "full_passage_text",
    "reviewer_decision",
    "reviewer_confirmed",
    "reviewer_notes",
)


def validate_review_csv(
    *,
    working_csv: Path = DEFAULT_WORKING_CSV,
    orig_csv: Path = DEFAULT_ORIG_CSV,
    all_pairs_jsonl: Path = DEFAULT_ALL_PAIRS,
    check_min_60: bool = False,
) -> dict[str, object]:
    """Validate a human-review working copy read-only and return structured diagnostics."""
    errors: list[str] = []

    if not working_csv.is_file():
        return {"valid": False, "errors": [f"Working copy not found: {working_csv}"], "summary": {}}

    with orig_csv.open("r", encoding="utf-8", newline="") as fh:
        orig_rows = list(csv.DictReader(fh))
    orig_by_id = {r["row_id"]: r for r in orig_rows}

    pairs_by_id = {
        row["row_id"]: row
        for row in (
            json.loads(ln)
            for ln in all_pairs_jsonl.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        )
    }

    with working_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = list(reader.fieldnames or [])
        work_rows = list(reader)

    # 1. Schema check
    missing_cols = [c for c in list(IMMUTABLE_COLS) + list(REQUIRED_EDITABLE_COLS) if c not in cols]
    if missing_cols:
        errors.append(f"Missing required column(s): {missing_cols}")
        return {"valid": False, "errors": errors, "summary": {"rows": len(work_rows)}}

    if len(work_rows) != len(orig_rows):
        errors.append(f"Row count mismatch: expected {len(orig_rows)}, found {len(work_rows)}.")

    seen_ids: set[str] = set()
    decision_counts: Counter[str] = Counter()
    confirmed_counts: Counter[str] = Counter()
    override_count = 0
    decided_confirmed_60_eligible = 0

    for idx, row in enumerate(work_rows, start=2):  # 1-indexed header -> data starts line 2
        rid = (row.get("row_id") or "").strip()
        if not rid:
            errors.append(f"Line {idx}: empty row_id.")
            continue
        if rid in seen_ids:
            errors.append(f"Line {idx} ({rid}): duplicate row_id.")
            continue
        seen_ids.add(rid)

        if rid not in orig_by_id:
            errors.append(f"Line {idx} ({rid}): unknown row_id not in original manual_review_sheet.csv.")
            continue

        orig = orig_by_id[rid]
        for col in IMMUTABLE_COLS:
            if row.get(col) != orig.get(col):
                errors.append(
                    f"{rid}: immutable column '{col}' was modified "
                    f"(expected {orig.get(col)!r}, got {row.get(col)!r})."
                )

        # Full passage integrity check
        src_passage = pairs_by_id[rid]["passage"]
        if row.get("full_passage_text") != src_passage:
            errors.append(f"{rid}: 'full_passage_text' does not match exact source passage in all_pairs.jsonl.")

        # Editable reviewer fields (strict validation)
        decision = (row.get("reviewer_decision") or "").strip().upper()
        confirmed = (row.get("reviewer_confirmed") or "").strip().upper()
        notes = (row.get("reviewer_notes") or "").strip()
        proposed = str(row.get("proposed_label") or "").strip()

        decision_counts[decision or "<BLANK>"] += 1
        confirmed_counts[confirmed or "<BLANK>"] += 1

        if confirmed not in VALID_CONFIRMED:
            errors.append(
                f"{rid}: invalid/incomplete reviewer_confirmed={row.get('reviewer_confirmed')!r} "
                "(must be TRUE or FALSE)."
            )

        if decision not in VALID_DECISIONS:
            errors.append(
                f"{rid}: invalid/incomplete reviewer_decision={row.get('reviewer_decision')!r} "
                "(must be RELEVANT, NOT_RELEVANT, or NEEDS_DISCUSSION)."
            )
            continue

        # Detect override against proposed_label
        is_override = (proposed == "1" and decision == "NOT_RELEVANT") or (
            proposed == "0" and decision == "RELEVANT"
        )
        if is_override:
            override_count += 1
            if not notes:
                errors.append(
                    f"{rid}: override ({proposed} -> {decision}) requires non-empty reviewer_notes."
                )

        if decision == "NEEDS_DISCUSSION" and not notes:
            errors.append(f"{rid}: NEEDS_DISCUSSION requires non-empty reviewer_notes.")

        if confirmed == "TRUE" and decision in ("RELEVANT", "NOT_RELEVANT"):
            decided_confirmed_60_eligible += 1

    if check_min_60 and decided_confirmed_60_eligible < 60:
        errors.append(
            f"Minimum 60 confirmed binary-reviewed pairs NOT met: "
            f"{decided_confirmed_60_eligible}/60 (RELEVANT/NOT_RELEVANT with reviewer_confirmed=TRUE)."
        )

    summary = {
        "working_csv": str(working_csv),
        "total_rows": len(work_rows),
        "decision_counts": dict(sorted(decision_counts.items())),
        "confirmed_counts": dict(sorted(confirmed_counts.items())),
        "override_count": override_count,
        "confirmed_binary_eligible_count": decided_confirmed_60_eligible,
        "error_count": len(errors),
    }
    return {"valid": len(errors) == 0, "summary": summary, "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate manual_review_working_copy.csv (read-only).")
    parser.add_argument("--working-csv", type=Path, default=DEFAULT_WORKING_CSV)
    parser.add_argument("--check-min-60", action="store_true", help="Fail if fewer than 60 rows confirmed TRUE.")
    args = parser.parse_args()

    result = validate_review_csv(working_csv=args.working_csv, check_min_60=args.check_min_60)
    print(json.dumps(result["summary"], indent=2))
    if result["errors"]:
        print(f"\nVALIDATION FAILED ({len(result['errors'])} issue(s)):")
        for msg in result["errors"][:20]:
            print(f"  - {msg}")
        if len(result["errors"]) > 20:
            print(f"  ... ({len(result['errors']) - 20} more issue(s) omitted)")
        return 1
    print("\nVALIDATION PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
