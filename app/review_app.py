"""Local Streamlit Human Confirmation Interface for VAIDH Stage 05 Relevance Pairs.

Run locally inside `.venv`:
    .\\.venv\\Scripts\\streamlit.exe run app/review_app.py

Strict safety guarantees:
- Read-only with respect to `manual_review_sheet.csv`, `all_pairs.jsonl`,
  `ai_review_results.csv`, and `easy_negative_replacement_candidates.csv`.
- Persists reviewer decisions ONLY to `manual_review_working_copy.csv` (via atomic
  write), editing only `reviewer_decision`, `reviewer_confirmed`, and `reviewer_notes`.
- Never auto-confirms any pair: the reviewer must explicitly choose a decision AND
  explicitly tick confirmation before saving `reviewer_confirmed = TRUE`.
- Exposes ZERO private Client A or Client B material (only Stage 05 `train` public corpus).
- AI-assisted triage columns are clearly labeled as AI suggestions, NEVER human review.
"""

from __future__ import annotations

import csv
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR

DATASET_DIR = ARTIFACTS_DIR / "stage05" / "dataset"
WORKING_CSV_PATH = DATASET_DIR / "manual_review_working_copy.csv"
AI_REVIEW_CSV_PATH = DATASET_DIR / "ai_review_results.csv"
REPLACEMENT_CSV_PATH = DATASET_DIR / "easy_negative_replacement_candidates.csv"

VALID_DECISIONS: tuple[str, ...] = ("RELEVANT", "NOT_RELEVANT", "NEEDS_DISCUSSION")
PRIVATE_MARKERS: tuple[str, ...] = (
    "matter-a",
    "matter-b",
    "client_a",
    "client_b",
    "a-cedar-741",
    "b-lotus-963",
)
MINIMUM_HUMAN_CONFIRMED_THRESHOLD = 60
EDITABLE_FIELDS: tuple[str, ...] = ("reviewer_decision", "reviewer_confirmed", "reviewer_notes")


def _assert_no_private_markers(records: list[dict[str, str]]) -> None:
    """Reject any record containing private Client A / Client B identifiers."""
    for rec in records:
        haystack = " ".join(str(v) for v in rec.values()).lower()
        for marker in PRIVATE_MARKERS:
            if marker in haystack:
                raise ValueError(
                    f"Privacy violation blocked: private marker {marker!r} found in {rec.get('row_id')}."
                )


def load_review_records(
    *,
    working_csv: Path = WORKING_CSV_PATH,
    ai_csv: Path = AI_REVIEW_CSV_PATH,
    replacement_csv: Path = REPLACEMENT_CSV_PATH,
) -> tuple[list[str], list[dict[str, str]], dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """Load working copy rows plus read-only AI review and replacement suggestion maps."""
    with working_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        work_rows = list(reader)

    _assert_no_private_markers(work_rows)

    ai_by_id: dict[str, dict[str, str]] = {}
    if ai_csv.is_file():
        with ai_csv.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                ai_by_id[row["row_id"]] = row

    repl_by_id: dict[str, dict[str, str]] = {}
    if replacement_csv.is_file():
        with replacement_csv.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                repl_by_id[row["row_id"]] = row

    return fieldnames, work_rows, ai_by_id, repl_by_id


def compute_review_progress(work_rows: list[dict[str, str]]) -> dict[str, Any]:
    """Compute honest human-review progress counts from working copy rows."""
    total = len(work_rows)
    confirmed_binary = 0
    confirmed_total = 0
    needs_discussion = 0
    overrides = 0
    unreviewed = 0

    for row in work_rows:
        dec = (row.get("reviewer_decision") or "").strip().upper()
        conf = (row.get("reviewer_confirmed") or "").strip().upper()
        proposed = str(row.get("proposed_label") or "").strip()

        if not dec and not conf:
            unreviewed += 1
            continue
        if dec == "NEEDS_DISCUSSION":
            needs_discussion += 1
        if conf == "TRUE":
            confirmed_total += 1
            if dec in ("RELEVANT", "NOT_RELEVANT"):
                confirmed_binary += 1
        if (proposed == "1" and dec == "NOT_RELEVANT") or (
            proposed == "0" and dec == "RELEVANT"
        ):
            overrides += 1

    return {
        "total": total,
        "confirmed_total": confirmed_total,
        "confirmed_binary": confirmed_binary,
        "needs_discussion": needs_discussion,
        "overrides": overrides,
        "unreviewed": unreviewed,
        "threshold": MINIMUM_HUMAN_CONFIRMED_THRESHOLD,
        "threshold_met": confirmed_binary >= MINIMUM_HUMAN_CONFIRMED_THRESHOLD,
    }


def validate_single_decision(
    *,
    proposed_label: str,
    reviewer_decision: str,
    reviewer_confirmed: bool,
    reviewer_notes: str,
) -> list[str]:
    """Validate one reviewer submission before writing to disk."""
    errors: list[str] = []
    dec = (reviewer_decision or "").strip().upper()
    notes = (reviewer_notes or "").strip()
    proposed = str(proposed_label or "").strip()

    if dec not in VALID_DECISIONS:
        errors.append("Please explicitly select RELEVANT, NOT_RELEVANT, or NEEDS_DISCUSSION before saving.")
        return errors

    is_override = (proposed == "1" and dec == "NOT_RELEVANT") or (
        proposed == "0" and dec == "RELEVANT"
    )
    if is_override and not notes:
        errors.append(
            f"Reviewer notes are mandatory when overriding proposed_label ({proposed} -> {dec})."
        )
    if dec == "NEEDS_DISCUSSION" and not notes:
        errors.append("Reviewer notes are mandatory when selecting NEEDS_DISCUSSION.")
    if reviewer_confirmed and dec == "NEEDS_DISCUSSION":
        # Allow saving NEEDS_DISCUSSION with confirmed=TRUE only as acknowledged? Better to keep FALSE or clarify.
        errors.append(
            "Keep 'Confirm binary decision' unchecked for NEEDS_DISCUSSION (it does not count toward the 60 binary pairs)."
        )
    return errors


def save_single_decision(
    *,
    working_csv: Path,
    row_id: str,
    reviewer_decision: str,
    reviewer_confirmed: bool,
    reviewer_notes: str,
) -> dict[str, str]:
    """Atomically persist ONE row's editable reviewer fields in `working_csv`.

    Leaves all other rows and all immutable source columns completely unchanged.
    """
    with working_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    for col in EDITABLE_FIELDS:
        if col not in fieldnames:
            raise ValueError(f"Missing editable column {col!r} in {working_csv}")

    target_row: dict[str, str] | None = None
    for row in rows:
        if row.get("row_id") == row_id:
            target_row = row
            break
    if target_row is None:
        raise KeyError(f"row_id {row_id!r} not found in {working_csv}")

    errors = validate_single_decision(
        proposed_label=target_row.get("proposed_label", ""),
        reviewer_decision=reviewer_decision,
        reviewer_confirmed=reviewer_confirmed,
        reviewer_notes=reviewer_notes,
    )
    if errors:
        raise ValueError(" ".join(errors))

    target_row["reviewer_decision"] = reviewer_decision.strip().upper()
    target_row["reviewer_confirmed"] = "TRUE" if reviewer_confirmed else "FALSE"
    target_row["reviewer_notes"] = reviewer_notes.strip()

    # Atomic write in the same directory so a crash never truncates the CSV
    fd, tmp_name = tempfile.mkstemp(
        prefix=".review_tmp_", suffix=".csv", dir=str(working_csv.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp_path, working_csv)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise

    return dict(target_row)


def run_streamlit_app() -> None:
    """Render the interactive local Streamlit review application."""
    import streamlit as st

    st.set_page_config(
        page_title="VAIDH Stage 05 — Human Relevance Review",
        layout="wide",
    )

    st.title("VAIDH Stage 05 — Human Relevance Review")
    st.warning(
        "**AI-assisted triage is NOT human review.** Read the complete question and full passage "
        "below before making a decision. Decisions are persisted **only** to "
        "`artifacts/stage05/dataset/manual_review_working_copy.csv`. Nothing is auto-confirmed, "
        "and zero private Client A / Client B data is loaded."
    )

    if not WORKING_CSV_PATH.is_file():
        st.error(f"Working copy not found: `{WORKING_CSV_PATH}`")
        return

    _, work_rows, ai_by_id, repl_by_id = load_review_records()
    progress = compute_review_progress(work_rows)

    # Top progress bar & metrics
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Pairs", progress["total"])
    c2.metric("Confirmed Binary (TRUE)", f"{progress['confirmed_binary']} / {progress['threshold']}")
    c3.metric("Unreviewed (Blank)", progress["unreviewed"])
    c4.metric("NEEDS_DISCUSSION", progress["needs_discussion"])
    c5.metric("Overrides vs Proposed", progress["overrides"])

    st.progress(min(1.0, progress["confirmed_binary"] / max(1, progress["threshold"])))
    if progress["threshold_met"]:
        st.success("Minimum 60 confirmed binary human-reviewed pairs threshold is MET.")
    else:
        st.info(
            f"Minimum 60 confirmed binary human-reviewed pairs threshold is **NOT YET MET** "
            f"({progress['confirmed_binary']}/60 confirmed TRUE as RELEVANT or NOT_RELEVANT)."
        )

    # Sidebar filters & navigation
    st.sidebar.header("Filter & Navigate")
    filter_mode = st.sidebar.selectbox(
        "Show pairs",
        options=[
            "All (70)",
            "Unreviewed (blank decision)",
            "Needs Human Attention (AI flag)",
            "AI NEEDS_DISCUSSION",
            "Easy Negative Reuse (sc-fe54c077efe58bec)",
        ],
    )

    def _matches_filter(row: dict[str, str]) -> bool:
        rid = row["row_id"]
        ai = ai_by_id.get(rid, {})
        if filter_mode == "Unreviewed (blank decision)":
            return not (row.get("reviewer_decision") or "").strip()
        if filter_mode == "Needs Human Attention (AI flag)":
            return (ai.get("requires_human_attention") or "").strip().upper() == "TRUE"
        if filter_mode == "AI NEEDS_DISCUSSION":
            return (ai.get("ai_suggested_label") or "").strip().upper() == "NEEDS_DISCUSSION"
        if filter_mode == "Easy Negative Reuse (sc-fe54c077efe58bec)":
            return row.get("document_id") == "sc-fe54c077efe58bec"
        return True

    filtered_rows = [r for r in work_rows if _matches_filter(r)]
    st.sidebar.caption(f"Showing {len(filtered_rows)} of {len(work_rows)} pair(s).")

    if not filtered_rows:
        st.info("No rows match the selected filter.")
        return

    row_ids = [r["row_id"] for r in filtered_rows]
    if "selected_row_id" not in st.session_state or st.session_state["selected_row_id"] not in row_ids:
        st.session_state["selected_row_id"] = row_ids[0]

    cur_idx = row_ids.index(st.session_state["selected_row_id"])
    nav1, nav2 = st.sidebar.columns(2)
    if nav1.button("← Previous", disabled=(cur_idx == 0)):
        st.session_state["selected_row_id"] = row_ids[cur_idx - 1]
        st.rerun()
    if nav2.button("Next →", disabled=(cur_idx >= len(row_ids) - 1)):
        st.session_state["selected_row_id"] = row_ids[cur_idx + 1]
        st.rerun()

    chosen_rid = st.sidebar.selectbox(
        "Jump to pair",
        options=row_ids,
        index=cur_idx,
        format_func=lambda rid: (
            f"{rid} [{next(r['question_id'] for r in filtered_rows if r['row_id'] == rid)}] "
            f"{'✓' if (next(r.get('reviewer_confirmed','') for r in filtered_rows if r['row_id'] == rid) == 'TRUE') else '·'}"
        ),
    )
    if chosen_rid != st.session_state["selected_row_id"]:
        st.session_state["selected_row_id"] = chosen_rid
        st.rerun()

    row = filtered_rows[row_ids.index(st.session_state["selected_row_id"])]
    rid = row["row_id"]
    ai = ai_by_id.get(rid, {})
    repl = repl_by_id.get(rid)

    # Pair detail view
    st.subheader(f"{rid} — {row['question_id']} ({row['split_role']} | {row['pair_kind']})")
    st.markdown(f"**Question:** {row['question']}")

    meta_l, meta_r = st.columns(2)
    with meta_l:
        st.markdown(
            f"**Document ID:** `{row['document_id']}`  \n"
            f"**Case Family ID:** `{row['case_family_id']}`  \n"
            f"**Offsets:** `{row['offset_start']}`–`{row['offset_end']}` "
            f"(`{len(row.get('full_passage_text', ''))}` chars)"
        )
    with meta_r:
        proposed_text = "1 (RELEVANT)" if str(row["proposed_label"]) == "1" else "0 (NOT_RELEVANT)"
        st.markdown(
            f"**Proposed Label:** `{proposed_text}`  \n"
            f"**Original Reason:** {row.get('reason', '')}"
        )

    st.markdown("#### Full Passage Text (untruncated)")
    st.text_area(
        label=f"Full passage for {rid}",
        value=row.get("full_passage_text", ""),
        height=240,
        disabled=True,
        label_visibility="collapsed",
    )

    # Read-only AI-assisted triage box
    with st.expander(
        f"AI-Assisted Triage (NOT Human Review) — Suggested: {ai.get('ai_suggested_label', 'N/A')} | "
        f"Confidence: {ai.get('ai_confidence', 'N/A')} | "
        f"Attention: {ai.get('requires_human_attention', 'N/A')}",
        expanded=True,
    ):
        st.markdown(
            f"**AI Suggested Label:** `{ai.get('ai_suggested_label', 'N/A')}`  \n"
            f"**AI Confidence:** `{ai.get('ai_confidence', 'N/A')}`  \n"
            f"**Source Integrity Status:** `{ai.get('source_integrity_status', 'N/A')}`  \n"
            f"**Requires Human Attention:** `{ai.get('requires_human_attention', 'N/A')}`  \n"
            f"**AI Reasoning:** {ai.get('ai_reason', 'No AI triage loaded.')}"
        )

    if repl is not None:
        with st.expander("Easy-Negative Reuse Reference (NOT Applied Automatically)", expanded=False):
            st.markdown(
                f"**Concern:** {repl.get('reuse_quality_concern', '')}  \n"
                f"**Candidate Replacement Doc:** `{repl.get('candidate_document_id', '')}` "
                f"(`{repl.get('candidate_case_family_id', '')}`) — {repl.get('candidate_title', '')}  \n"
                f"**Candidate Offsets:** `{repl.get('candidate_offset_start', '')}`–"
                f"`{repl.get('candidate_offset_end', '')}` | "
                f"Leakage Check: `{repl.get('leakage_check_status', '')}` | "
                f"Applied Automatically: `{repl.get('applied_automatically', 'FALSE')}`  \n"
                f"**Preview:** {repl.get('candidate_passage_preview', '')}"
            )

    # Human decision form (NEVER auto-confirmed!)
    st.markdown("---")
    st.markdown("#### Your Human Reviewer Decision")
    saved_dec = (row.get("reviewer_decision") or "").strip().upper()
    saved_conf = (row.get("reviewer_confirmed") or "").strip().upper() == "TRUE"
    saved_notes = row.get("reviewer_notes") or ""

    options = ["", "RELEVANT", "NOT_RELEVANT", "NEEDS_DISCUSSION"]
    default_idx = options.index(saved_dec) if saved_dec in options else 0

    with st.form(key=f"review_form_{rid}"):
        selected_dec = st.selectbox(
            "Reviewer Decision (must be explicitly selected)",
            options=options,
            index=default_idx,
            format_func=lambda v: "— Select decision —" if v == "" else v,
        )
        notes_input = st.text_area(
            "Reviewer Notes (mandatory for overrides vs proposed_label or NEEDS_DISCUSSION)",
            value=saved_notes,
            height=90,
        )
        confirm_cb = st.checkbox(
            "I have personally read the question and FULL passage above and confirm this decision (reviewer_confirmed = TRUE).",
            value=saved_conf,
        )
        submitted = st.form_submit_button("Save decision", type="primary")

    if submitted:
        errs = validate_single_decision(
            proposed_label=row.get("proposed_label", ""),
            reviewer_decision=selected_dec,
            reviewer_confirmed=confirm_cb,
            reviewer_notes=notes_input,
        )
        if errs:
            for e in errs:
                st.error(e)
        else:
            save_single_decision(
                working_csv=WORKING_CSV_PATH,
                row_id=rid,
                reviewer_decision=selected_dec,
                reviewer_confirmed=confirm_cb,
                reviewer_notes=notes_input,
            )
            st.success(
                f"Saved decision for **{rid}**: decision=`{selected_dec}`, "
                f"confirmed=`{'TRUE' if confirm_cb else 'FALSE'}`."
            )
            st.rerun()


if __name__ == "__main__":
    run_streamlit_app()
