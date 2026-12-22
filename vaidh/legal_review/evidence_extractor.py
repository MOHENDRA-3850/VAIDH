"""Dynamic, access-controlled evidence extraction for Task 4.1.

Reads strictly from the SQLite document registry (`vaidh.db`) via `AccessGuard`.
Never imports `review_example.json` or `claim_checks.jsonl`. Preserves exact
native Unicode text (including PDF ligatures), page numbers, zero-based codepoint
offsets, and SHA-256 passage hashes.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from vaidh.security.access_control import AccessContext, AccessGuard
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.hashing import sha256_text

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}

INR_RE = re.compile(r"\bINR\s*([0-9][0-9,]*(?:\.[0-9]+)?)\b", re.IGNORECASE)
DATE_RE = re.compile(
    r"\b([0-9]{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+([0-9]{4})\b",
    re.IGNORECASE,
)


def norm_match_text(text: str) -> str:
    """Return NFKC- and whitespace-normalized copy strictly for matching (never stored as source)."""
    return " ".join(unicodedata.normalize("NFKC", text).split())


def extract_amounts_inr(text: str) -> list[int]:
    """Extract all INR integer amounts in order from text."""
    return [int(float(m.group(1).replace(",", ""))) for m in INR_RE.finditer(norm_match_text(text))]


def extract_iso_dates(text: str) -> list[str]:
    """Extract calendar dates normalized as YYYY-MM-DD."""
    out: list[str] = []
    for m in DATE_RE.finditer(norm_match_text(text)):
        day, mon, yr = int(m.group(1)), _MONTHS[m.group(2).lower()], int(m.group(3))
        out.append(f"{yr:04d}-{mon:02d}-{day:02d}")
    return out


@dataclass(frozen=True)
class SourcePassage:
    document_id: str
    version_id: str
    matter_id: str | None
    page: int
    offset_start: int
    offset_end: int
    exact_text: str
    passage_sha256: str
    extraction_method: str
    active_status: int


def get_authorized_page_text(
    db: VaidhDatabase,
    guard: AccessGuard,
    context: AccessContext,
    document_id: str,
    *,
    version: str | None = None,
    page: int = 1,
) -> tuple[dict[str, Any], str, str]:
    """Authorize access via AccessGuard, then return (doc_record, exact_page_text, extraction_method)."""
    doc_rec = guard.require_document_access(context, document_id, version=version, action="read")
    with db.connect() as conn:
        row = conn.execute(
            """
            SELECT native_text, extraction_method
            FROM document_pages
            WHERE document_id = ? AND version = ? AND page_number = ?
            """,
            (doc_rec["document_id"], doc_rec["version"], page),
        ).fetchone()
    if row is None:
        raise KeyError(f"Page {page} not found for {doc_rec['document_id']}@{doc_rec['version']}")
    return doc_rec, str(row["native_text"]), str(row["extraction_method"])


def split_paragraph_blocks(text: str) -> list[tuple[str, int, int, str]]:
    """Split synthetic matter page text into labeled blocks (label, start, end, exact_text)."""
    matches = list(re.finditer(r"(?m)^([PRB][0-9]+)\.\s", text))
    blocks: list[tuple[str, int, int, str]] = []
    for i, m in enumerate(matches):
        lbl = m.group(1)
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block_text = text[start:end].rstrip("\n")
        blocks.append((lbl, start, start + len(block_text), block_text))
    return blocks


def find_sentence_span(text: str, pattern: re.Pattern[str]) -> tuple[int, int, str] | None:
    """Locate the first exact sentence in `text` whose NFKC-copy matches `pattern`."""
    # Split on sentence-ending periods followed by whitespace/newline while preserving exact offsets
    sent_bounds: list[tuple[int, int]] = []
    start = 0
    for m in re.finditer(r"\.(?=\s|$)", text):
        end = m.end()
        seg = text[start:end]
        if seg.strip():
            # Trim leading whitespace cleanly to preserve tight offsets
            lead = len(seg) - len(seg.lstrip())
            sent_bounds.append((start + lead, end))
        start = end
    if start < len(text) and text[start:].strip():
        seg = text[start:]
        lead = len(seg) - len(seg.lstrip())
        sent_bounds.append((start + lead, len(text)))

    for s, e in sent_bounds:
        exact = text[s:e]
        if pattern.search(norm_match_text(exact)):
            return s, e, exact
    return None


def make_passage(
    doc_rec: dict[str, Any],
    *,
    page: int,
    offset_start: int,
    offset_end: int,
    exact_text: str,
    extraction_method: str,
) -> dict[str, Any]:
    return {
        "document_id": doc_rec["document_id"],
        "version_id": doc_rec["version"],
        "matter_id": doc_rec.get("matter_id"),
        "page": page,
        "offset_start": offset_start,
        "offset_end": offset_end,
        "exact_text": exact_text,
        "passage_sha256": sha256_text(exact_text),
        "extraction_method": extraction_method,
        "active_status": int(doc_rec.get("active_status", 0)),
        "source_filename": doc_rec.get("original_filename"),
    }


def extract_account_fields(
    db: VaidhDatabase,
    guard: AccessGuard,
    context: AccessContext,
    document_id: str,
    *,
    version: str,
    page: int = 1,
) -> dict[str, Any]:
    """Dynamically extract payment status, amount paid, payment date, and no-dues stance."""
    doc_rec, text, method = get_authorized_page_text(
        db, guard, context, document_id, version=version, page=page
    )
    nt = norm_match_text(text)

    # Determine document role / attribution
    if re.search(r"petitioner says|PETITION\b", nt, re.IGNORECASE):
        speaker = "petitioner"
    elif re.search(r"respondent says|RESPONSE\b", nt, re.IGNORECASE):
        speaker = "respondent"
    else:
        speaker = "party_document"

    has_no_court_finding = bool(re.search(r"no court finding", nt, re.IGNORECASE))

    # 1. Payment status & amount received/paid
    partial_span = find_sentence_span(text, re.compile(r"received only INR", re.IGNORECASE))
    full_span = find_sentence_span(text, re.compile(r"payment was completed in full", re.IGNORECASE))
    paid_amt_span = find_sentence_span(text, re.compile(r"INR\s*[0-9,]+\s+was paid on", re.IGNORECASE))

    if partial_span is not None:
        payment_status = "partial_payment_asserted"
        status_evidence = make_passage(
            doc_rec, page=page, offset_start=partial_span[0], offset_end=partial_span[1],
            exact_text=partial_span[2], extraction_method=method,
        )
        amts = extract_amounts_inr(partial_span[2])
        amount_paid = amts[0] if amts else None
        amount_evidence = status_evidence
    elif full_span is not None:
        payment_status = "full_payment_asserted"
        status_evidence = make_passage(
            doc_rec, page=page, offset_start=full_span[0], offset_end=full_span[1],
            exact_text=full_span[2], extraction_method=method,
        )
        if paid_amt_span is not None:
            amts = extract_amounts_inr(paid_amt_span[2])
            amount_paid = amts[0] if amts else None
            amount_evidence = make_passage(
                doc_rec, page=page, offset_start=paid_amt_span[0], offset_end=paid_amt_span[1],
                exact_text=paid_amt_span[2], extraction_method=method,
            )
        else:
            amount_paid = None
            amount_evidence = None
    else:
        payment_status = "unknown"
        status_evidence = None
        amount_paid = None
        amount_evidence = None

    # 2. Payment / receipt date (strictly NEVER confuse invoice date or due date!)
    missing_date_span = find_sentence_span(
        text, re.compile(r"does not state the date of the INR", re.IGNORECASE)
    )
    if missing_date_span is not None:
        payment_date = None
        payment_date_status = "missing"
        date_evidence = make_passage(
            doc_rec, page=page, offset_start=missing_date_span[0], offset_end=missing_date_span[1],
            exact_text=missing_date_span[2], extraction_method=method,
        )
    elif paid_amt_span is not None and extract_iso_dates(paid_amt_span[2]):
        payment_date = extract_iso_dates(paid_amt_span[2])[0]
        payment_date_status = "asserted"
        date_evidence = make_passage(
            doc_rec, page=page, offset_start=paid_amt_span[0], offset_end=paid_amt_span[1],
            exact_text=paid_amt_span[2], extraction_method=method,
        )
    else:
        payment_date = None
        payment_date_status = "missing"
        date_evidence = None

    # 3. No-dues certificate stance
    nd_dispute = find_sentence_span(
        text, re.compile(r"disputes that the certificate was voluntary", re.IGNORECASE)
    )
    nd_voluntary = find_sentence_span(
        text, re.compile(r"no-dues certificate.*signed voluntarily", re.IGNORECASE)
    )
    if nd_dispute is not None:
        nd_status = "disputed_involuntary_asserted"
        nd_evidence = make_passage(
            doc_rec, page=page, offset_start=nd_dispute[0], offset_end=nd_dispute[1],
            exact_text=nd_dispute[2], extraction_method=method,
        )
    elif nd_voluntary is not None:
        nd_status = "voluntary_asserted"
        nd_evidence = make_passage(
            doc_rec, page=page, offset_start=nd_voluntary[0], offset_end=nd_voluntary[1],
            exact_text=nd_voluntary[2], extraction_method=method,
        )
    else:
        nd_status = "not_stated"
        nd_evidence = None

    return {
        "document_id": doc_rec["document_id"],
        "version_id": doc_rec["version"],
        "matter_id": doc_rec["matter_id"],
        "active_status": int(doc_rec["active_status"]),
        "revision_of": doc_rec.get("revision_of"),
        "sha256": doc_rec["sha256"],
        "source_filename": doc_rec["original_filename"],
        "speaker_attribution": speaker,
        "is_judicial_finding": False,
        "contains_no_court_finding_disclaimer": has_no_court_finding,
        "fields": {
            "payment_status": {
                "value": payment_status,
                "evidence_kind": f"party_assertion_{speaker}",
                "evidence": status_evidence,
            },
            "amount_paid": {
                "value": amount_paid,
                "currency": "INR" if amount_paid is not None else None,
                "evidence_kind": f"party_assertion_{speaker}",
                "evidence": amount_evidence,
            },
            "payment_date": {
                "value": payment_date,
                "status": payment_date_status,
                "evidence_kind": "explicit_missing_statement" if payment_date_status == "missing" else f"party_assertion_{speaker}",
                "evidence": date_evidence,
            },
            "no_dues_certificate": {
                "value": nd_status,
                "evidence_kind": f"party_assertion_{speaker}",
                "evidence": nd_evidence,
            },
        },
        "paragraph_blocks": [
            make_passage(doc_rec, page=page, offset_start=s, offset_end=e, exact_text=bt, extraction_method=method)
            | {"block_label": lbl}
            for lbl, s, e, bt in split_paragraph_blocks(text)
        ],
    }
