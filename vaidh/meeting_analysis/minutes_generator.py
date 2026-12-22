"""Structured Client A meeting minutes generated strictly from PREDICTED role spans.

Preserves exact source turn IDs, offsets, and verbatim quotations. Never invents
assignees, dates, deadlines, or commitments; leaves missing values as 'not stated'.
Keeps tentative RECOMMENDATION proposals strictly separate from active ACTION_ITEMs.
Enforces `matter-a` ownership via AccessGuard.
"""

from __future__ import annotations

import re
from typing import Any

from vaidh.meeting_analysis.preprocessing import MeetingSpanExample
from vaidh.security.access_control import AccessContext, AccessGuard

_DATE_RE = re.compile(
    r"\b([0-9]{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+[0-9]{4})\b",
    re.IGNORECASE,
)
_KNOWN_SPEAKER_RE = re.compile(r"\b(Nisha|Arjun|Meera)\b")
_UNASSIGNED_RE = re.compile(r"not assigned|leave both fields unassigned|no deadline|not set a deadline", re.IGNORECASE)
_DEFERRAL_OR_NEGATION_RE = re.compile(r"have not agreed|no one is authorised|not a commitment|keep any draft for review", re.IGNORECASE)


def _extract_meeting_header(full_text: str) -> dict[str, Any]:
    date_m = re.search(r"Meeting date:\s*([^\.\n]+)", full_text)
    spk_m = re.search(r"Speakers:\s*([^\n]+)", full_text)
    participants: list[str] = []
    if spk_m:
        participants = [p.strip().rstrip(".") for p in spk_m.group(1).split(",") if p.strip()]
    return {
        "meeting_title": full_text.splitlines()[0].strip() if full_text.splitlines() else "Unknown",
        "meeting_date": date_m.group(1).strip() if date_m else "not stated",
        "participants": participants,
    }


def _provenance(ex: MeetingSpanExample, pred_label: str, conf: float) -> dict[str, Any]:
    return {
        "turn_id": ex.turn_id,
        "span_id": ex.span_id,
        "speaker": ex.speaker,
        "offset_start": ex.offset_start,
        "offset_end": ex.offset_end,
        "exact_text": ex.target_text,
        "predicted_role": pred_label,
        "prediction_confidence": conf,
        "source_file": ex.source_file,
    }


def generate_client_a_minutes(
    *,
    full_transcript_text: str,
    examples: list[MeetingSpanExample],
    predicted_label_names: list[str],
    confidences: list[float],
    actor_context: AccessContext,
    guard: AccessGuard,
) -> dict[str, Any]:
    """Generate structured, source-traceable Client A minutes from predicted role spans."""
    # Enforce strict Client A ownership (Client A meeting stays private even though in public_eval!)
    guard.require_access(
        actor_context,
        target_resource_id="matter-a-meeting",
        target_matter_id="matter-a",
        target_scope="private_meeting",
        resource_type="meeting_minutes",
        action="generate",
    )

    header = _extract_meeting_header(full_transcript_text)
    items_by_turn: dict[str, list[tuple[MeetingSpanExample, str, float]]] = {}
    for ex, pred, conf in zip(examples, predicted_label_names, confidences):
        items_by_turn.setdefault(ex.turn_id, []).append((ex, pred, conf))

    facts: list[dict[str, Any]] = []
    document_statuses: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    action_items: list[dict[str, Any]] = []
    proposals_not_authorised: list[dict[str, Any]] = []
    open_questions: list[dict[str, Any]] = []
    risks: list[dict[str, Any]] = []
    legal_refs: list[dict[str, Any]] = []
    dates_and_events: list[dict[str, Any]] = []

    for ex, pred, conf in zip(examples, predicted_label_names, confidences):
        prov = _provenance(ex, pred, conf)
        turn_text = " ".join(e.target_text for e, _, _ in items_by_turn[ex.turn_id])

        if pred == "FACT":
            facts.append({"statement": ex.target_text, "provenance": prov})
        elif pred == "DOCUMENT_STATUS":
            document_statuses.append({"status_note": ex.target_text, "provenance": prov})
        elif pred == "DECISION":
            decisions.append({
                "decision": ex.target_text,
                "status_note": "deferral_or_restriction" if _DEFERRAL_OR_NEGATION_RE.search(turn_text) else "agreed_decision",
                "provenance": prov,
            })
        elif pred == "ACTION_ITEM":
            # Never invent assignee or deadline!
            turn_unassigned = bool(_UNASSIGNED_RE.search(turn_text))
            is_not_authorised = bool(re.search(r"have not agreed|no one is authorised|not a commitment", turn_text, re.IGNORECASE))
            if is_not_authorised:
                # Safeguard: never convert a rejected/tentative proposal into an active task
                proposals_not_authorised.append({
                    "proposal": ex.target_text,
                    "status": "not_authorised_or_tentative",
                    "provenance": prov,
                })
                continue

            if "not assigned" in ex.target_text.lower() or "unassigned" in turn_text.lower():
                assignee = "not stated"
            elif re.match(r"^(I will|I accept)\b", ex.target_text):
                assignee = ex.speaker
            else:
                m_spk = _KNOWN_SPEAKER_RE.search(ex.target_text)
                assignee = m_spk.group(1) if m_spk else "not stated"

            dm_span = _DATE_RE.search(ex.target_text)
            if turn_unassigned and not dm_span:
                deadline = "not stated"
            elif dm_span:
                deadline = dm_span.group(1)
            else:
                # Check adjacent span inside SAME turn only if it has a predicted DEADLINE
                adj_dates = [
                    _DATE_RE.search(e.target_text).group(1)
                    for e, p, _ in items_by_turn[ex.turn_id]
                    if p == "DEADLINE" and _DATE_RE.search(e.target_text)
                ]
                deadline = adj_dates[0] if (adj_dates and not turn_unassigned) else "not stated"

            action_items.append({
                "action": ex.target_text,
                "responsible_person": assignee,
                "deadline": deadline,
                "provenance": prov,
            })
        elif pred == "RECOMMENDATION":
            proposals_not_authorised.append({
                "proposal": ex.target_text,
                "status": "suggestion_only_not_authorised",
                "provenance": prov,
            })
        elif pred == "OPEN_QUESTION":
            open_questions.append({"question": ex.target_text, "provenance": prov})
        elif pred == "RISK":
            risks.append({"risk": ex.target_text, "provenance": prov})
        elif pred in ("LEGAL_REFERENCE", "LEGAL_INTERPRETATION"):
            legal_refs.append({"reference": ex.target_text, "kind": pred, "provenance": prov})
        elif pred in ("DEADLINE", "SCHEDULED_EVENT"):
            dates_and_events.append({"item": ex.target_text, "kind": pred, "provenance": prov})

    return {
        "matter_id": "matter-a",
        "meeting_id": "matter-a-meeting",
        "split_assignment_preserved": "public_eval",
        "privacy_scope": "private_matter_a_only",
        "meeting_information": header,
        "generated_from": "predicted_semantic_roles_only_no_gold_labels",
        "total_spans_processed": len(examples),
        "sections": {
            "key_factual_statements": facts,
            "document_statuses": document_statuses,
            "decisions": decisions,
            "active_action_items": action_items,
            "proposals_and_suggestions_not_authorised": proposals_not_authorised,
            "unresolved_questions": open_questions,
            "risks": risks,
            "legal_and_factual_references": legal_refs,
            "dates_and_scheduled_events": dates_and_events,
        },
        "disclaimer": (
            "Minutes generated from predicted semantic roles on the synthetic Client A transcript. "
            "Unknown assignees and deadlines are preserved strictly as 'not stated'. Suggestions "
            "are isolated from active actions. Statements remain party assertions, not court findings."
        ),
    }


def render_minutes_markdown(minutes: dict[str, Any]) -> str:
    """Render structured Client A minutes dict into readable Markdown with turn/offset citations."""
    info = minutes["meeting_information"]
    sec = minutes["sections"]
    lines = [
        f"# Structured Minutes — {info['meeting_title']}",
        "",
        f"- **Matter Scope:** `{minutes['matter_id']}` *(PRIVATE — never expose to Client B)*",
        f"- **Meeting ID:** `{minutes['meeting_id']}` *(split: `{minutes['split_assignment_preserved']}` — never used in training/selection)*",
        f"- **Meeting Date:** {info['meeting_date']}",
        f"- **Participants:** {', '.join(info['participants']) if info['participants'] else 'not stated'}",
        f"- **Generated From:** `{minutes['generated_from']}` (`{minutes['total_spans_processed']}` spans)",
        "",
    ]

    def _emit_list(title: str, items: list[dict[str, Any]], fmt) -> None:
        lines.append(f"## {title} (`{len(items)}`)")
        if not items:
            lines.append("- *(none detected)*")
        for it in items:
            lines.append(fmt(it))
        lines.append("")

    _emit_list("Key Factual Statements", sec["key_factual_statements"], lambda x: f"- {x['statement']} *(`{x['provenance']['turn_id']}`, `{x['provenance']['speaker']}`, `{x['provenance']['offset_start']}-{x['provenance']['offset_end']}`)*")
    _emit_list("Required / Referenced Documents", sec["document_statuses"], lambda x: f"- {x['status_note']} *(`{x['provenance']['turn_id']}`, `{x['provenance']['offset_start']}-{x['provenance']['offset_end']}`)*")
    _emit_list("Decisions", sec["decisions"], lambda x: f"- **[{x['status_note']}]** {x['decision']} *(`{x['provenance']['turn_id']}`, `{x['provenance']['speaker']}`, `{x['provenance']['offset_start']}-{x['provenance']['offset_end']}`)*")
    _emit_list("Active Action Items", sec["active_action_items"], lambda x: f"- {x['action']} — **Owner:** `{x['responsible_person']}` | **Deadline:** `{x['deadline']}` *(`{x['provenance']['turn_id']}`, `{x['provenance']['offset_start']}-{x['provenance']['offset_end']}`)*")
    _emit_list("Proposals / Suggestions (NOT Authorised Actions)", sec["proposals_and_suggestions_not_authorised"], lambda x: f"- **[{x['status']}]** {x['proposal']} *(`{x['provenance']['turn_id']}`, `{x['provenance']['speaker']}`, `{x['provenance']['offset_start']}-{x['provenance']['offset_end']}`)*")
    _emit_list("Unresolved Questions", sec["unresolved_questions"], lambda x: f"- {x['question']} *(`{x['provenance']['turn_id']}`, `{x['provenance']['offset_start']}-{x['provenance']['offset_end']}`)*")
    _emit_list("Risks", sec["risks"], lambda x: f"- {x['risk']} *(`{x['provenance']['turn_id']}`, `{x['provenance']['offset_start']}-{x['provenance']['offset_end']}`)*")
    _emit_list("Legal / Conceptual References", sec["legal_and_factual_references"], lambda x: f"- **[{x['kind']}]** {x['reference']} *(`{x['provenance']['turn_id']}`, `{x['provenance']['offset_start']}-{x['provenance']['offset_end']}`)*")
    _emit_list("Dates & Deadlines", sec["dates_and_scheduled_events"], lambda x: f"- **[{x['kind']}]** {x['item']} *(`{x['provenance']['turn_id']}`, `{x['provenance']['offset_start']}-{x['provenance']['offset_end']}`)*")

    lines.extend(["---", f"*{minutes['disclaimer']}*"])
    return "\n".join(lines) + "\n"
