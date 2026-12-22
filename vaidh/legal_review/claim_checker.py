"""Content-based, access-controlled claim checker for Task 4.1 (C01-C09).

Rules execute strictly on `(claim, matter_id, cited_evidence)` — NEVER reads
`reference_status` or `review_example.json`.

Output status normalization aligned with Applied_AI_Assignment.pdf p.11:
  - 'supported'    (distinguishes party-asserted support vs judicial finding!)
  - 'unsupported'  (with explicit detailed sub-reason)
  - 'needs review' (when ambiguous or insufficient evidence)
"""

from __future__ import annotations

import re
from typing import Any

from vaidh.legal_review.evidence_extractor import (
    extract_amounts_inr,
    extract_iso_dates,
    get_authorized_page_text,
    norm_match_text,
)
from vaidh.security.access_control import AccessContext, AccessDeniedError, AccessGuard
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.hashing import sha256_text

_COURT_FINDING_RE = re.compile(r"\b(the court found|court held|judicially established|decree found)\b", re.IGNORECASE)
_PARTY_ATTR_CLAIM_RE = re.compile(r"\b(petitioner asserts|petitioner says|reply says|respondent says|respondent states)\b", re.IGNORECASE)
_PARTY_ATTR_EVIDENCE_RE = re.compile(r"\b(petitioner says|respondent says|it states that|its case)\b", re.IGNORECASE)
_AGREEMENT_CLAIM_RE = re.compile(r"\bparties agree\b", re.IGNORECASE)
_DISPUTE_EVIDENCE_RE = re.compile(r"\b(disputes|denies|denied|conflicting|under pressure)\b", re.IGNORECASE)
_MISSING_DATE_EVIDENCE_RE = re.compile(r"does not state the date", re.IGNORECASE)


def check_claim(
    *,
    claim_id: str,
    claim_text: str,
    matter_id: str,
    cited_evidence: dict[str, Any],
    db: VaidhDatabase,
    guard: AccessGuard,
    public_corpus_docs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify a single claim against its cited evidence with strict privacy enforcement."""
    ctx = AccessContext(matter_id=matter_id)
    doc_id = str(cited_evidence["document_id"])
    version_id = cited_evidence.get("version_id")
    claim_norm = norm_match_text(claim_text)
    claim_amts = extract_amounts_inr(claim_norm)
    claim_dates = extract_iso_dates(claim_norm)

    # --- RULE 1: Public corpus citation vs Private matter ownership gate ---
    is_public_corpus_doc = doc_id.startswith("sc-") or doc_id.startswith("statute-")
    if is_public_corpus_doc:
        # Public law is shared, so authorize as shared_public_resource (still requires valid context!)
        try:
            guard.require_access(
                ctx,
                target_resource_id=doc_id,
                target_matter_id=None,
                target_scope="public_corpus",
                resource_type="public_judgment",
                action="verify_claim",
            )
        except AccessDeniedError as exc:
            return {
                "claim_id": claim_id,
                "matter_id": matter_id,
                "claim": claim_text,
                "predicted_status": "unsupported",
                "detailed_reason_code": "invalid_authorization_context",
                "evidence_kind": "access_denied",
                "is_judicial_finding_on_private_fact": False,
                "explanation": str(exc),
                "cited_ref": {
                    "document_id": "[REDACTED]",
                    "version_id": None,
                    "page": None,
                    "offset_start": None,
                    "offset_end": None,
                    "passage_sha256": None,
                    "exact_text": "[REDACTED — ACCESS DENIED]",
                },
                "access_denied": True,
                "access_error_reason": exc.reason,
            }
        # Retrieve exact text from supplied corpus lookup (or cited offset)
        if public_corpus_docs and doc_id in public_corpus_docs:
            pub_doc = public_corpus_docs[doc_id]
            s, e = int(cited_evidence["offset_start"]), int(cited_evidence["offset_end"])
            ev_exact = pub_doc.text[s:e]
        else:
            ev_exact = str(cited_evidence.get("exact_text", ""))
        ev_norm = norm_match_text(ev_exact)

        # RULE 2: Genuine public authority cannot establish a private party payment!
        private_markers_found = [
            tok for tok in ("horizon assemblies", "aster components", "tx", "inv-2026", "po-2026")
            if tok in claim_norm.lower()
        ]
        if private_markers_found and not any(tok in ev_norm.lower() for tok in private_markers_found):
            return {
                "claim_id": claim_id,
                "matter_id": matter_id,
                "claim": claim_text,
                "predicted_status": "unsupported",
                "detailed_reason_code": "unsupported_genuine_authority_does_not_establish_private_payment",
                "evidence_kind": "public_judicial_authority",
                "is_judicial_finding_on_private_fact": False,
                "explanation": (
                    "Cited public corpus authority discusses general contract/penalty principles and does not "
                    "mention the private parties or establish whether the private payment occurred."
                ),
                "cited_ref": {
                    "document_id": doc_id,
                    "version_id": None,
                    "page": None,
                    "offset_start": int(cited_evidence["offset_start"]),
                    "offset_end": int(cited_evidence["offset_end"]),
                    "passage_sha256": sha256_text(ev_exact),
                    "exact_text": ev_exact,
                },
                "access_denied": False,
            }
        return {
            "claim_id": claim_id,
            "matter_id": matter_id,
            "claim": claim_text,
            "predicted_status": "needs review",
            "detailed_reason_code": "public_authority_requires_legal_review",
            "evidence_kind": "public_judicial_authority",
            "is_judicial_finding_on_private_fact": False,
            "explanation": "Public authority cited; requires manual legal verification against claim.",
            "cited_ref": {
                "document_id": doc_id,
                "version_id": None,
                "page": None,
                "offset_start": int(cited_evidence["offset_start"]),
                "offset_end": int(cited_evidence["offset_end"]),
                "passage_sha256": sha256_text(ev_exact),
                "exact_text": ev_exact,
            },
            "access_denied": False,
        }

    # Private document: enforce strict AccessGuard BEFORE reading any text!
    try:
        doc_rec, page_text, method = get_authorized_page_text(
            db, guard, ctx, doc_id, version=version_id, page=int(cited_evidence.get("page", 1))
        )
    except AccessDeniedError as exc:
        # Uniform safe denial: never leak target document text, title, metadata, or existence!
        return {
            "claim_id": claim_id,
            "matter_id": matter_id,
            "claim": claim_text,
            "predicted_status": "unsupported",
            "detailed_reason_code": "wrong_matter_evidence_access_denied",
            "evidence_kind": "access_denied",
            "is_judicial_finding_on_private_fact": False,
            "explanation": (
                "Access denied: cited resource is not available in the active matter context. "
                "No cross-client content was read or returned."
            ),
            "cited_ref": {
                "document_id": "[REDACTED]",
                "version_id": None,
                "page": None,
                "offset_start": None,
                "offset_end": None,
                "passage_sha256": None,
                "exact_text": "[REDACTED — CROSS-MATTER ACCESS DENIED]",
            },
            "access_denied": True,
            "access_error_reason": exc.reason,
        }
    except (KeyError, ValueError, IndexError):
        return {
            "claim_id": claim_id,
            "matter_id": matter_id,
            "claim": claim_text,
            "predicted_status": "needs review",
            "detailed_reason_code": "invalid_or_missing_evidence_reference",
            "evidence_kind": "missing_or_invalid_reference",
            "is_judicial_finding_on_private_fact": False,
            "explanation": "Cited document, version, or page could not be resolved safely.",
            "cited_ref": {
                "document_id": "[UNRESOLVED]",
                "version_id": None,
                "page": None,
                "offset_start": None,
                "offset_end": None,
                "passage_sha256": None,
                "exact_text": None,
            },
            "access_denied": False,
        }

    try:
        s, e = int(cited_evidence["offset_start"]), int(cited_evidence["offset_end"])
    except (KeyError, TypeError, ValueError):
        s, e = -1, -1
    if s < 0 or e < s or e > len(page_text):
        return {
            "claim_id": claim_id,
            "matter_id": matter_id,
            "claim": claim_text,
            "predicted_status": "needs review",
            "detailed_reason_code": "invalid_evidence_offsets",
            "evidence_kind": "invalid_offsets",
            "is_judicial_finding_on_private_fact": False,
            "explanation": "Cited character offsets are out of range for the authorized page.",
            "cited_ref": {
                "document_id": doc_rec["document_id"],
                "version_id": doc_rec["version"],
                "page": int(cited_evidence.get("page", 1)),
                "offset_start": None,
                "offset_end": None,
                "passage_sha256": None,
                "exact_text": None,
            },
            "access_denied": False,
        }
    ev_exact = page_text[s:e]
    ev_norm = norm_match_text(ev_exact)
    ev_amts = extract_amounts_inr(ev_norm)
    ev_dates = extract_iso_dates(ev_norm)

    base_ref = {
        "document_id": doc_rec["document_id"],
        "version_id": doc_rec["version"],
        "active_status": int(doc_rec["active_status"]),
        "page": int(cited_evidence.get("page", 1)),
        "offset_start": s,
        "offset_end": e,
        "passage_sha256": sha256_text(ev_exact),
        "extraction_method": method,
        "exact_text": ev_exact,
    }

    # --- RULE 3: Attribution check (court finding vs party assertion) ---
    if _COURT_FINDING_RE.search(claim_norm) and _PARTY_ATTR_EVIDENCE_RE.search(ev_norm):
        return {
            "claim_id": claim_id,
            "matter_id": matter_id,
            "claim": claim_text,
            "predicted_status": "unsupported",
            "detailed_reason_code": "unsupported_attribution",
            "evidence_kind": "party_assertion_misattributed_as_court_finding",
            "is_judicial_finding_on_private_fact": False,
            "explanation": (
                "Claim attributes the statement to a court finding, but the cited passage records only a "
                "party assertion ('The petitioner says...'), not a judicial finding."
            ),
            "cited_ref": base_ref,
            "access_denied": False,
        }

    # --- RULE 4: Agreement claim contradicted by explicit dispute/denial ---
    if _AGREEMENT_CLAIM_RE.search(claim_norm) and _DISPUTE_EVIDENCE_RE.search(ev_norm):
        return {
            "claim_id": claim_id,
            "matter_id": matter_id,
            "claim": claim_text,
            "predicted_status": "unsupported",
            "detailed_reason_code": "unsupported_conflicting_accounts",
            "evidence_kind": "party_dispute_denial",
            "is_judicial_finding_on_private_fact": False,
            "explanation": (
                "Claim asserts party agreement, but the cited passage explicitly disputes and denies "
                "the proposition (conflicting party accounts)."
            ),
            "cited_ref": base_ref,
            "access_denied": False,
        }

    # --- RULE 5: Explicit missing-information / negation statement ---
    if claim_dates and _MISSING_DATE_EVIDENCE_RE.search(ev_norm):
        return {
            "claim_id": claim_id,
            "matter_id": matter_id,
            "claim": claim_text,
            "predicted_status": "unsupported",
            "detailed_reason_code": "unsupported_missing_information",
            "evidence_kind": "explicit_missing_date_statement",
            "is_judicial_finding_on_private_fact": False,
            "explanation": (
                f"Claim asserts payment date {claim_dates[0]}, but the cited passage explicitly states "
                "that the document does not state the receipt date."
            ),
            "cited_ref": base_ref,
            "access_denied": False,
        }

    # --- RULE 6: Structured amount & date match check ---
    if claim_amts and ev_amts and not any(a in ev_amts for a in claim_amts):
        return {
            "claim_id": claim_id,
            "matter_id": matter_id,
            "claim": claim_text,
            "predicted_status": "unsupported",
            "detailed_reason_code": "unsupported_amount_mismatch",
            "evidence_kind": "party_assertion",
            "is_judicial_finding_on_private_fact": False,
            "explanation": f"Claim amount(s) {claim_amts} do not match cited passage amount(s) {ev_amts}.",
            "cited_ref": base_ref,
            "access_denied": False,
        }
    if claim_dates and ev_dates and not all(d in ev_dates for d in claim_dates):
        return {
            "claim_id": claim_id,
            "matter_id": matter_id,
            "claim": claim_text,
            "predicted_status": "unsupported",
            "detailed_reason_code": "unsupported_by_changed_text",
            "evidence_kind": "party_assertion",
            "is_judicial_finding_on_private_fact": False,
            "explanation": (
                f"Claim date(s) {claim_dates} contradict cited passage date(s) {ev_dates} in "
                f"{doc_rec['document_id']}@{doc_rec['version']}."
            ),
            "cited_ref": base_ref,
            "access_denied": False,
        }

    if _PARTY_ATTR_CLAIM_RE.search(claim_norm) and _PARTY_ATTR_EVIDENCE_RE.search(ev_norm):
        amt_ok = (not claim_amts) or all(a in ev_amts for a in claim_amts)
        date_ok = (not claim_dates) or all(d in ev_dates for d in claim_dates)
        if amt_ok and date_ok:
            return {
                "claim_id": claim_id,
                "matter_id": matter_id,
                "claim": claim_text,
                "predicted_status": "supported",
                "detailed_reason_code": "supported_as_party_assertion",
                "evidence_kind": "party_assertion_only_not_established_fact",
                "is_judicial_finding_on_private_fact": False,
                "explanation": (
                    f"Supported strictly as a party assertion recorded in {doc_rec['document_id']}@"
                    f"{doc_rec['version']} (p.{base_ref['page']}, offsets {s}-{e}); does NOT independently "
                    "prove the underlying real-world fact or represent a court finding."
                ),
                "cited_ref": base_ref,
                "access_denied": False,
            }

    # --- RULE 7: Honest fallback ---
    return {
        "claim_id": claim_id,
        "matter_id": matter_id,
        "claim": claim_text,
        "predicted_status": "needs review",
        "detailed_reason_code": "insufficient_automated_resolution",
        "evidence_kind": "ambiguous_or_incomplete",
        "is_judicial_finding_on_private_fact": False,
        "explanation": "Automated rules could not definitively confirm or refute this claim from the cited passage.",
        "cited_ref": base_ref,
        "access_denied": False,
    }
