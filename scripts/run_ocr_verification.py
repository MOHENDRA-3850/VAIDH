"""Stage 02 OCR completion & CER quality verification script.

Processes EXACTLY the three pending pages:
1. data/raw_pdfs/controlled_ocr_en_scan.pdf (physical page 1, eng)
2. data/raw_pdfs/controlled_ocr_hi_scan.pdf (physical page 1, hin)
3. data/raw_pdfs/statute_contract_source_hi.pdf (physical page 2, hin)

Preserves:
- Original PDFs (strictly read-only)
- Native extraction text in `document_pages` (never overwritten)
- Duplicate & version relationships and client isolation rules
- Ground-truth file `ocr_ground_truth.jsonl` (strictly read-only)
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR, LOGS_DIR, SQLITE_DB_PATH
from vaidh.ingestion.document_registry import DocumentRegistry
from vaidh.ingestion.ocr_config import inspect_tesseract
from vaidh.ingestion.ocr_processor import OCRProcessor
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.hashing import sha256_text
from vaidh.utils.metrics import (
    character_error_rate,
    levenshtein_distance,
    normalize_for_metric,
)
from vaidh.utils.paths import ensure_output_dir, read_text_exact, resolve_data_path

PENDING_PAGES: tuple[dict[str, Any], ...] = (
    {
        "document_id": "controlled-ocr-en",
        "version": "v1",
        "path": "data/raw_pdfs/controlled_ocr_en_scan.pdf",
        "page_number": 1,
        "language": "en",
        "tess_lang": "eng",
        "trigger_reason": "empty_native_text,scanned_image_only,policy_force_ocr",
        "doc_status_on_success": "OCR_COMPLETED",
        "critical_tokens": ("OCR-2026-004", "480,000", "80,000", "NOT", "not"),
    },
    {
        "document_id": "controlled-ocr-hi",
        "version": "v1",
        "path": "data/raw_pdfs/controlled_ocr_hi_scan.pdf",
        "page_number": 1,
        "language": "hi",
        "tess_lang": "hin",
        "trigger_reason": "empty_native_text,scanned_image_only,policy_force_ocr",
        "doc_status_on_success": "OCR_COMPLETED",
        "critical_tokens": ("OCR-2026-004", "4,80,000", "80,000", "नहीं"),
    },
    {
        "document_id": "statute-contract-source-hi",
        "version": "download-snapshot",
        "path": "data/raw_pdfs/statute_contract_source_hi.pdf",
        "page_number": 2,
        "language": "hi",
        "tess_lang": "hin",
        "trigger_reason": "corrupted_devanagari_cmap_leading_i_matra:39/594",
        "doc_status_on_success": "OCR_FALLBACK_COMPLETED",
        "critical_tokens": (),
    },
)


def _load_ground_truth() -> dict[tuple[str, int], dict[str, Any]]:
    gt_path = resolve_data_path("data/references/ocr_ground_truth.jsonl")
    mapping: dict[tuple[str, int], dict[str, Any]] = {}
    for line in read_text_exact(gt_path).splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        mapping[(row["document_id"], int(row["page"]))] = row
    return mapping


def _edit_counts_alignment(ref: str, hyp: str) -> dict[str, int]:
    """Compute exact (substitutions, deletions, insertions, distance) via DP backtrace."""
    n, m = len(ref), len(hyp)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        rc = ref[i - 1]
        for j in range(1, m + 1):
            cost = 0 if rc == hyp[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,       # deletion
                dp[i][j - 1] + 1,       # insertion
                dp[i - 1][j - 1] + cost # match / substitution
            )
    i, j = n, m
    subs = dels = ins = 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and ref[i - 1] == hyp[j - 1]:
            i -= 1
            j -= 1
        elif i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + 1:
            subs += 1
            i -= 1
            j -= 1
        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            dels += 1
            i -= 1
        else:
            ins += 1
            j -= 1
    assert subs + dels + ins == dp[n][m]
    return {
        "substitutions": subs,
        "deletions": dels,
        "insertions": ins,
        "edit_distance": dp[n][m],
        "reference_chars": n,
        "hypothesis_chars": m,
    }


def run_ocr_verification(
    db_path: Path = SQLITE_DB_PATH,
    out_dir: Path = ARTIFACTS_DIR / "stage02",
    log_path: Path = LOGS_DIR / "ocr_verification.log",
) -> dict[str, Any]:
    ensure_output_dir(out_dir)
    ensure_output_dir(log_path.parent)

    log_lines: list[str] = []

    def log(msg: str) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        line = f"{ts} | {msg}"
        log_lines.append(line)
        print(line)

    log("Starting Stage 02 OCR completion & quality verification.")
    env_status = inspect_tesseract(required_languages=("eng", "hin"))
    log(
        f"Tesseract check: available={env_status.available}, exe={env_status.executable}, "
        f"version={env_status.version}, languages={list(env_status.languages)}, "
        f"missing={list(env_status.missing_languages)}"
    )

    if not env_status.available:
        log(f"BLOCKED: {env_status.error}")
        log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
        return {"status": "BLOCKED", "environment": env_status.__dict__}

    db = VaidhDatabase(db_path)
    registry = DocumentRegistry(db)
    ocr = OCRProcessor(dpi=300)
    ground_truth = _load_ground_truth()

    # Snapshot existing native_text hashes to PROVE zero mutation
    native_hashes_before: dict[tuple[str, str, int], str] = {}
    with db.connect() as conn:
        for row in conn.execute(
            "SELECT document_id, version, page_number, text_sha256 FROM document_pages"
        ).fetchall():
            native_hashes_before[(row["document_id"], row["version"], row["page_number"])] = row[
                "text_sha256"
            ]

    page_reports: list[dict[str, Any]] = []
    raw_dist_total = raw_ref_total = 0
    norm_dist_total = norm_ref_total = 0
    raw_cers: list[float] = []
    norm_cers: list[float] = []
    completed = 0
    failed = 0
    blocked = 0

    for spec in PENDING_PAGES:
        doc_id = spec["document_id"]
        ver = spec["version"]
        pg = spec["page_number"]
        lang = spec["language"]
        tess_lang = spec["tess_lang"]

        if not env_status.supports(tess_lang):
            log(f"BLOCKED {doc_id}@{ver} p.{pg}: missing language pack '{tess_lang}'.")
            blocked += 1
            page_reports.append(
                {
                    "document_id": doc_id,
                    "version": ver,
                    "path": spec["path"],
                    "page_number": pg,
                    "language": tess_lang,
                    "status": "BLOCKED",
                    "error": f"Missing tessdata '{tess_lang}'",
                    "cer": {"status": "NOT EVALUATED"},
                }
            )
            continue

        log(f"Running OCR on {spec['path']} p.{pg} (lang={tess_lang}, dpi=300)...")
        res = ocr.process_pdf_page(
            pdf_path=resolve_data_path(spec["path"]),
            document_id=doc_id,
            version=ver,
            page_number=pg,
            language=lang,
            source_reason=spec["trigger_reason"],
        )
        ocr.save_result(db, res)

        if res.status == "COMPLETED" and res.ocr_text is not None and res.ocr_text.strip():
            completed += 1
            registry.update_extraction_status(doc_id, ver, spec["doc_status_on_success"])
            log(
                f"COMPLETED {doc_id}@{ver} p.{pg}: chars={len(res.ocr_text)}, "
                f"stripped={len(res.ocr_text.strip())}, mean_conf={res.mean_confidence}"
            )
        elif res.status == "BLOCKED":
            blocked += 1
            registry.update_extraction_status(doc_id, ver, "OCR_BLOCKED")
            log(f"BLOCKED {doc_id}@{ver} p.{pg}: {res.error_message}")
        else:
            failed += 1
            registry.update_extraction_status(doc_id, ver, "OCR_FAILED")
            log(f"FAILED {doc_id}@{ver} p.{pg}: {res.error_message or 'Empty OCR output'}")

        # Evaluate CER where exact ground truth exists
        gt_row = ground_truth.get((doc_id, pg))
        cer_info: dict[str, Any]
        token_checks: dict[str, bool] = {}

        if res.ocr_text is not None:
            for tok in spec["critical_tokens"]:
                token_checks[tok] = tok in res.ocr_text

        if gt_row is not None and res.status == "COMPLETED" and res.ocr_text is not None:
            ref_text = gt_row["reference_text"]
            hyp_text = res.ocr_text

            # Raw CER (exact Unicode, exact newlines/spaces)
            raw_counts = _edit_counts_alignment(ref_text, hyp_text)
            raw_cer = character_error_rate(ref_text, hyp_text, collapse_whitespace=False, nfc=False)
            assert abs(raw_cer - (raw_counts["edit_distance"] / raw_counts["reference_chars"])) < 1e-12

            # Normalized CER (NFC Unicode + collapsed whitespace, identical rules for ref & hyp)
            ref_norm = normalize_for_metric(ref_text, collapse_whitespace=True, nfc=True)
            hyp_norm = normalize_for_metric(hyp_text, collapse_whitespace=True, nfc=True)
            norm_counts = _edit_counts_alignment(ref_norm, hyp_norm)
            norm_cer = character_error_rate(ref_text, hyp_text, collapse_whitespace=True, nfc=True)
            assert abs(norm_cer - (norm_counts["edit_distance"] / norm_counts["reference_chars"])) < 1e-12
            assert levenshtein_distance(ref_norm, hyp_norm) == norm_counts["edit_distance"]

            raw_dist_total += raw_counts["edit_distance"]
            raw_ref_total += raw_counts["reference_chars"]
            norm_dist_total += norm_counts["edit_distance"]
            norm_ref_total += norm_counts["reference_chars"]
            raw_cers.append(raw_cer)
            norm_cers.append(norm_cer)

            cer_info = {
                "status": "EVALUATED",
                "ground_truth_source": "data/references/ocr_ground_truth.jsonl",
                "normalization_raw": "None (exact Unicode code points, exact newlines & spaces)",
                "normalization_norm": "Unicode NFC + collapse all whitespace runs to single space",
                "raw": {"cer": raw_cer, "cer_pct": round(raw_cer * 100, 4), **raw_counts},
                "normalized": {"cer": norm_cer, "cer_pct": round(norm_cer * 100, 4), **norm_counts},
            }
            log(
                f"CER {doc_id} p.{pg}: raw={raw_cer*100:.2f}% "
                f"({raw_counts['edit_distance']}/{raw_counts['reference_chars']}), "
                f"norm={norm_cer*100:.2f}% "
                f"({norm_counts['edit_distance']}/{norm_counts['reference_chars']})"
            )
        else:
            cer_info = {
                "status": "NOT EVALUATED",
                "reason": (
                    "No ground-truth reference supplied for original statute PDF page."
                    if gt_row is None
                    else f"OCR status was {res.status}."
                ),
            }
            log(f"CER {doc_id} p.{pg}: NOT EVALUATED ({cer_info['reason']})")

        page_reports.append(
            {
                "document_id": doc_id,
                "version": ver,
                "path": spec["path"],
                "page_number": pg,
                "language": tess_lang,
                "engine": res.engine,
                "tesseract_version": env_status.version,
                "dpi": res.dpi,
                "status": res.status,
                "mean_confidence": round(res.mean_confidence, 2) if res.mean_confidence is not None else None,
                "char_count": len(res.ocr_text) if res.ocr_text is not None else 0,
                "stripped_char_count": len(res.ocr_text.strip()) if res.ocr_text is not None else 0,
                "word_count": len(res.ocr_text.split()) if res.ocr_text is not None else 0,
                "ocr_text_sha256": sha256_text(res.ocr_text) if res.ocr_text is not None else None,
                "ocr_text": res.ocr_text,
                "error_message": res.error_message,
                "provenance": res.provenance,
                "critical_token_checks": token_checks,
                "cer": cer_info,
            }
        )

    # Verify native_text in document_pages was NOT modified at all
    native_preserved = True
    with db.connect() as conn:
        for row in conn.execute(
            "SELECT document_id, version, page_number, text_sha256 FROM document_pages"
        ).fetchall():
            key = (row["document_id"], row["version"], row["page_number"])
            if native_hashes_before.get(key) != row["text_sha256"]:
                native_preserved = False
    log(f"Native extraction preservation check: passed={native_preserved}")

    overall_cer = {
        "evaluated_pages": len(raw_cers),
        "not_evaluated_pages": len(PENDING_PAGES) - len(raw_cers),
        "raw_micro_cer": (raw_dist_total / raw_ref_total) if raw_ref_total else None,
        "raw_micro_cer_pct": round(100 * raw_dist_total / raw_ref_total, 4) if raw_ref_total else None,
        "raw_macro_cer": (sum(raw_cers) / len(raw_cers)) if raw_cers else None,
        "raw_macro_cer_pct": round(100 * sum(raw_cers) / len(raw_cers), 4) if raw_cers else None,
        "raw_total_edit_distance": raw_dist_total,
        "raw_total_reference_chars": raw_ref_total,
        "normalized_micro_cer": (norm_dist_total / norm_ref_total) if norm_ref_total else None,
        "normalized_micro_cer_pct": round(100 * norm_dist_total / norm_ref_total, 4) if norm_ref_total else None,
        "normalized_macro_cer": (sum(norm_cers) / len(norm_cers)) if norm_cers else None,
        "normalized_macro_cer_pct": round(100 * sum(norm_cers) / len(norm_cers), 4) if norm_cers else None,
        "normalized_total_edit_distance": norm_dist_total,
        "normalized_total_reference_chars": norm_ref_total,
    }

    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "tesseract_available": env_status.available,
            "executable": env_status.executable,
            "version": env_status.version,
            "languages": list(env_status.languages),
            "missing_languages": list(env_status.missing_languages),
        },
        "summary": {
            "pages_attempted": len(PENDING_PAGES),
            "pages_completed": completed,
            "pages_failed": failed,
            "pages_blocked": blocked,
            "native_extraction_preserved": native_preserved,
            "overall_cer": overall_cer,
        },
        "pages": page_reports,
    }

    (out_dir / "ocr_quality_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Update stage02_summary.json cleanly preserving all existing Stage 02 fields
    summary_path = out_dir / "stage02_summary.json"
    if summary_path.is_file():
        s2 = json.loads(summary_path.read_text(encoding="utf-8"))
    else:
        s2 = {}

    doc_status_counts = dict(
        sorted(Counter(d["extraction_status"] for d in registry.list_documents()).items())
    )
    with db.connect() as conn:
        ocr_status_counts = dict(
            sorted(
                Counter(
                    r["status"] for r in conn.execute("SELECT status FROM ocr_results").fetchall()
                ).items()
            )
        )
    s2["registry_stats"] = registry.get_stats()
    s2["document_extraction_statuses"] = doc_status_counts
    s2["ocr_status_counts"] = ocr_status_counts
    s2["ocr_details"] = [
        {
            "document_id": p["document_id"],
            "version": p["version"],
            "page_number": p["page_number"],
            "language": p["language"],
            "status": p["status"],
            "mean_confidence": p.get("mean_confidence"),
            "char_count": p.get("char_count"),
            "error_message": p.get("error_message"),
            "cer_status": p["cer"]["status"],
            "raw_cer_pct": p["cer"]["raw"]["cer_pct"] if p["cer"]["status"] == "EVALUATED" else None,
            "norm_cer_pct": p["cer"]["normalized"]["cer_pct"] if p["cer"]["status"] == "EVALUATED" else None,
        }
        for p in page_reports
    ]
    s2["ocr_overall_cer"] = overall_cer
    s2["tesseract_available"] = env_status.available
    s2["tesseract_version"] = env_status.version
    s2["tesseract_languages"] = list(env_status.languages)
    s2["version_conflicts"] = registry.detect_version_conflicts()
    summary_path.write_text(json.dumps(s2, indent=2, ensure_ascii=False), encoding="utf-8")

    # Update extracted_pages_metadata.json ocr_status fields cleanly
    meta_path = out_dir / "extracted_pages_metadata.json"
    if meta_path.is_file():
        meta_rows = json.loads(meta_path.read_text(encoding="utf-8"))
        status_lookup = {
            (p["document_id"], p["version"], p["page_number"]): p["status"] for p in page_reports
        }
        for row in meta_rows:
            key = (row["document_id"], row["version"], row["page_number"])
            if key in status_lookup:
                row["ocr_status"] = status_lookup[key]
        meta_path.write_text(json.dumps(meta_rows, indent=2, ensure_ascii=False), encoding="utf-8")

    log(f"OCR verification finished: completed={completed}, failed={failed}, blocked={blocked}.")
    log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    run_ocr_verification()
