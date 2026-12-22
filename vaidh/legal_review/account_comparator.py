"""Petition vs response_v1 vs response_v2 comparison and exact version diffing."""

from __future__ import annotations

from typing import Any

from vaidh.legal_review.evidence_extractor import (
    extract_account_fields,
    get_authorized_page_text,
    split_paragraph_blocks,
)
from vaidh.security.access_control import AccessContext, AccessGuard
from vaidh.storage.database import VaidhDatabase


def compare_petition_and_response(
    db: VaidhDatabase,
    guard: AccessGuard,
    context: AccessContext,
    *,
    petition_doc_id: str = "matter-a-petition",
    petition_version: str = "v1",
    response_doc_id: str = "matter-a-response",
    response_version: str = "v1",
) -> dict[str, Any]:
    """Compare a matter's petition against a chosen response version dynamically."""
    pet = extract_account_fields(db, guard, context, petition_doc_id, version=petition_version)
    resp = extract_account_fields(db, guard, context, response_doc_id, version=response_version)

    comparisons: list[dict[str, Any]] = []
    for field_name in ("payment_status", "amount_paid", "payment_date", "no_dues_certificate"):
        pf = pet["fields"][field_name]
        rf = resp["fields"][field_name]

        pv, rv = pf["value"], rf["value"]
        if field_name == "payment_date":
            if pv is None and rv is not None:
                status = "one_missing_one_asserted"
            elif pv is not None and rv is None:
                status = "one_asserted_one_missing"
            elif pv == rv:
                status = "consistent_assertions"
            else:
                status = "conflicting_assertions_no_court_finding"
        elif pv == rv:
            status = "consistent_assertions"
        else:
            status = "conflicting_assertions_no_court_finding"

        comparisons.append(
            {
                "field": field_name,
                "petition": pf,
                "response": rf,
                "response_version": response_version,
                "comparison_status": status,
                "is_judicial_finding": False,
                "resolution_note": (
                    "Both documents contain party assertions only; no bank statement or judicial finding "
                    "is recorded here."
                ),
            }
        )

    return {
        "matter_id": context.matter_id,
        "petition_document": f"{petition_doc_id}@{petition_version}",
        "response_document": f"{response_doc_id}@{response_version}",
        "response_active_status": resp["active_status"],
        "comparisons": comparisons,
        "petition_extracted": pet,
        "response_extracted": resp,
    }


def diff_response_versions(
    db: VaidhDatabase,
    guard: AccessGuard,
    context: AccessContext,
    *,
    document_id: str = "matter-a-response",
    old_version: str = "v1",
    new_version: str = "v2",
    page: int = 1,
) -> dict[str, Any]:
    """Produce exact paragraph-level diff between two versions of the same document."""
    old_rec, old_text, _ = get_authorized_page_text(db, guard, context, document_id, version=old_version, page=page)
    new_rec, new_text, _ = get_authorized_page_text(db, guard, context, document_id, version=new_version, page=page)

    old_blocks = {lbl: (s, e, bt) for lbl, s, e, bt in split_paragraph_blocks(old_text)}
    new_blocks = {lbl: (s, e, bt) for lbl, s, e, bt in split_paragraph_blocks(new_text)}
    all_labels = sorted(set(old_blocks) | set(new_blocks))

    changes: list[dict[str, Any]] = []
    unchanged_labels: list[str] = []
    for lbl in all_labels:
        in_old = lbl in old_blocks
        in_new = lbl in new_blocks
        if in_old and not in_new:
            s, e, bt = old_blocks[lbl]
            changes.append(
                {
                    "block_label": lbl,
                    "change_type": "REMOVED",
                    "old_version": old_version,
                    "new_version": new_version,
                    "old_offsets": [s, e],
                    "old_text": bt,
                    "new_offsets": None,
                    "new_text": None,
                }
            )
        elif in_new and not in_old:
            s, e, bt = new_blocks[lbl]
            changes.append(
                {
                    "block_label": lbl,
                    "change_type": "ADDED",
                    "old_version": old_version,
                    "new_version": new_version,
                    "old_offsets": None,
                    "old_text": None,
                    "new_offsets": [s, e],
                    "new_text": bt,
                }
            )
        else:
            os_, oe_, ot = old_blocks[lbl]
            ns_, ne_, nt = new_blocks[lbl]
            if ot == nt:
                unchanged_labels.append(lbl)
            else:
                changes.append(
                    {
                        "block_label": lbl,
                        "change_type": "MODIFIED",
                        "old_version": old_version,
                        "new_version": new_version,
                        "old_offsets": [os_, oe_],
                        "old_text": ot,
                        "new_offsets": [ns_, ne_],
                        "new_text": nt,
                    }
                )

    old_fields = extract_account_fields(db, guard, context, document_id, version=old_version, page=page)["fields"]
    new_fields = extract_account_fields(db, guard, context, document_id, version=new_version, page=page)["fields"]
    field_diffs = []
    for fname in ("payment_status", "amount_paid", "payment_date", "no_dues_certificate"):
        ov, nv = old_fields[fname]["value"], new_fields[fname]["value"]
        if ov != nv:
            field_diffs.append(
                {
                    "field": fname,
                    "old_value": ov,
                    "new_value": nv,
                    "old_evidence": old_fields[fname]["evidence"],
                    "new_evidence": new_fields[fname]["evidence"],
                }
            )

    return {
        "document_id": document_id,
        "old_version": old_version,
        "old_active_status": int(old_rec["active_status"]),
        "old_sha256": old_rec["sha256"],
        "new_version": new_version,
        "new_active_status": int(new_rec["active_status"]),
        "new_revision_of": new_rec.get("revision_of"),
        "new_sha256": new_rec["sha256"],
        "authoritative_version_note": (
            f"Per SQLite registry, {old_version} is currently ACTIVE (active_status=1) and "
            f"{new_version} is INACTIVE (active_status=0, revision_of={new_rec.get('revision_of')}). "
            "Do not treat inactive v2 as authoritative unless explicitly activated."
            if int(old_rec["active_status"]) == 1 and int(new_rec["active_status"]) == 0
            else "Check active_status values explicitly."
        ),
        "unchanged_block_labels": unchanged_labels,
        "block_changes": changes,
        "structured_field_changes": field_diffs,
    }
