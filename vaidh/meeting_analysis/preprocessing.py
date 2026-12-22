"""Reproducible contextual preprocessing for meeting semantic-role classification.

Strictly excludes gold `label`, `origin`, `original_turn_id`, `split`, and reference
files from model inputs. Loads surrounding full transcript context via `source_file`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from vaidh.meeting_analysis.dataset_audit import load_label_schema
from vaidh.utils.paths import read_text_exact, resolve_data_path


@dataclass(frozen=True)
class MeetingSpanExample:
    meeting_id: str
    span_id: str
    turn_id: str
    speaker: str
    offset_start: int
    offset_end: int
    target_text: str
    prev_context: str
    next_context: str
    model_input_text: str
    label_id: int
    label_name: str
    split: str
    source_file: str


def _build_input(speaker: str, prev_ctx: str, target: str, next_ctx: str) -> str:
    """Build clean contextual encoder input using ONLY observable transcript fields."""
    prev_trim = prev_ctx[-180:].strip()
    next_trim = next_ctx[:140].strip()
    return f"[{speaker}] {prev_trim} [TARGET] {target} [/TARGET] {next_trim}"


def load_split_examples(
    split: str,
    *,
    prev_window_chars: int = 200,
    next_window_chars: int = 160,
) -> list[MeetingSpanExample]:
    """Load exact contextual span examples for a split ('train', 'dev', or 'public_eval')."""
    if split not in ("train", "dev", "public_eval"):
        raise ValueError(f"Invalid split: {split!r}")

    _, name_to_id, _ = load_label_schema()
    m_dir = resolve_data_path("data/meetings")
    rows = [
        json.loads(ln)
        for ln in read_text_exact(m_dir / f"{split}.jsonl").splitlines()
        if ln.strip()
    ]

    examples: list[MeetingSpanExample] = []
    for rec in rows:
        txt = read_text_exact(resolve_data_path(rec["source_file"]))
        mid = str(rec["meeting_id"])
        spans = sorted(rec["spans"], key=lambda s: (int(s["offset_start"]), int(s["offset_end"])))
        for idx, sp in enumerate(spans):
            s_off = int(sp["offset_start"])
            e_off = int(sp["offset_end"])
            exact = txt[s_off:e_off]
            if exact != sp["text"]:
                raise ValueError(f"Offset mismatch in {mid} {sp.get('span_id')}")

            # Observable surrounding context from adjacent transcript text (never gold labels!)
            prev_raw = txt[max(0, s_off - prev_window_chars) : s_off]
            next_raw = txt[e_off : min(len(txt), e_off + next_window_chars)]
            speaker = str(sp.get("speaker") or "Speaker")
            lbl_name = str(sp["label"])
            examples.append(
                MeetingSpanExample(
                    meeting_id=mid,
                    span_id=str(sp["span_id"]),
                    turn_id=str(sp["turn_id"]),
                    speaker=speaker,
                    offset_start=s_off,
                    offset_end=e_off,
                    target_text=exact,
                    prev_context=prev_raw,
                    next_context=next_raw,
                    model_input_text=_build_input(speaker, prev_raw, exact, next_raw),
                    label_id=name_to_id[lbl_name],
                    label_name=lbl_name,
                    split=split,
                    source_file=str(rec["source_file"]),
                )
            )
    return examples
