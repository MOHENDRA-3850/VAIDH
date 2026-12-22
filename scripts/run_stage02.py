"""Stage 02 pipeline runner: PDF discovery, registry, required-page extraction, OCR, NER & chunking.

Strictly obeys:
- data/required_inputs.json (only the 4 public sample pages + 5 one-page client PDFs).
- Read-only access to Applied_AI_Student_Pack.
- Honest BLOCKED status for OCR pages when Tesseract/tessdata is unavailable.
- Preserves original active/inactive state (response_v1 active, response_v2 inactive).
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from configs.settings import ARTIFACTS_DIR, SQLITE_DB_PATH, get_data_root
from vaidh.ingestion.chunker import chunk_page_text, save_chunks
from vaidh.ingestion.document_registry import DocumentRegistry
from vaidh.ingestion.ner import extract_entities, save_entities
from vaidh.ingestion.ocr_processor import OCRProcessor
from vaidh.ingestion.pdf_processor import (
    discover_pdf,
    discover_pdfs_in_dir,
    extract_pdf_pages,
    serialize_pages_json,
    summarize_pages,
)
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.logging_config import configure_logging
from vaidh.utils.paths import ensure_output_dir, read_text_exact, resolve_data_path

CLIENT_ID_BY_MATTER: dict[str, str] = {
    "matter-a": "aster-components",
    "matter-b": "malabar-trading",
}


def run_stage02(db_path: Path = SQLITE_DB_PATH, out_dir: Path = ARTIFACTS_DIR / "stage02") -> dict[str, Any]:
    logger = configure_logging("stage02")
    ensure_output_dir(out_dir)

    data_root = get_data_root()
    req = json.loads(read_text_exact(resolve_data_path("data/required_inputs.json")))
    dm = json.loads(read_text_exact(resolve_data_path("data/document_manifest.json")))

    # Reset only our generated Stage 02 DB file? No, keep idempotent schema init in place.
    db = VaidhDatabase(db_path)
    registry = DocumentRegistry(db)
    ocr = OCRProcessor(dpi=300)

    # 1. Discover ALL PDFs in the read-only assignment pack
    discovered_raw = discover_pdfs_in_dir(data_root / "data" / "raw_pdfs", relative_to=data_root)
    discovered_matters = discover_pdfs_in_dir(data_root / "data" / "matters", relative_to=data_root)
    all_discovered = discovered_raw + discovered_matters
    logger.info(f"Discovered {len(all_discovered)} PDFs ({len(discovered_raw)} raw, {len(discovered_matters)} client).")

    # Map required sample pages from data/required_inputs.json
    required_pages_by_path: dict[str, dict[str, Any]] = {
        entry["path"]: entry for entry in req["pdf_processing_samples"]
    }

    registration_outcomes: list[dict[str, Any]] = []
    all_extracted_pages = []
    all_ocr_results = []
    all_entities = []
    all_chunks = []

    # 2. Register all public raw PDFs (preserving duplicate alias!)
    for meta in dm["public_raw_documents"]:
        rel_path = meta["path"]
        disc = discover_pdf(resolve_data_path(rel_path), display_path=rel_path)
        outcome = registry.register_document(
            document_id=meta["document_id"],
            version=meta["version_id"],
            matter_id=None,
            client_id=None,
            document_type="public_raw_pdf",
            scope="shared_public",
            original_filename=disc.filename,
            source_path=rel_path,
            sha256=disc.sha256,
            revision_of=None,
            active_status=True,
            language=meta.get("language", "en"),
            page_count=disc.page_count,
            is_synthetic=bool(meta.get("synthetic", False)),
            extraction_status="DISCOVERED_SOURCE_ONLY",
            title=meta["document_id"],
            notes=meta.get("purpose"),
        )
        registration_outcomes.append(outcome.__dict__)
        logger.info(outcome.message)

    # 3. Register all 5 private client PDFs (preserving exact active_at_start & revision_of!)
    for meta in dm["private_matter_documents"]:
        rel_path = meta["path"]
        matter_id = meta["matter_id"]
        client_id = CLIENT_ID_BY_MATTER[matter_id]
        disc = discover_pdf(resolve_data_path(rel_path), display_path=rel_path)
        outcome = registry.register_document(
            document_id=meta["document_id"],
            version=meta["version_id"],
            matter_id=matter_id,
            client_id=client_id,
            document_type="private_matter_pdf",
            scope=f"private_{matter_id}",
            original_filename=disc.filename,
            source_path=rel_path,
            sha256=disc.sha256,
            revision_of=meta.get("revision_of"),
            active_status=bool(meta["active_at_start"]),
            language=meta.get("language", "en"),
            page_count=disc.page_count,
            is_synthetic=bool(meta.get("synthetic", False)),
            extraction_status="DISCOVERED",
            title=meta.get("title"),
            notes=f"Owner: {client_id} ({matter_id})",
        )
        registration_outcomes.append(outcome.__dict__)
        logger.info(outcome.message)

    # 4. Extract ONLY required public sample pages (4 pages across 4 PDFs)
    for meta in dm["public_raw_documents"]:
        rel_path = meta["path"]
        if rel_path not in required_pages_by_path:
            continue
        spec = required_pages_by_path[rel_path]
        force_ocr = spec["mode"] == "ocr"
        pages = extract_pdf_pages(
            resolve_data_path(rel_path),
            document_id=meta["document_id"],
            version=meta["version_id"],
            language=spec["language"],
            pages=spec["pages"],
            force_ocr=force_ocr,
        )
        registry.save_pages(pages)
        all_extracted_pages.extend(pages)

        for p in pages:
            if p.requires_ocr:
                ocr_res = ocr.process_pdf_page(
                    pdf_path=resolve_data_path(rel_path),
                    document_id=p.document_id,
                    version=p.version,
                    page_number=p.page_number,
                    language=spec["language"],
                    source_reason=",".join(p.quality_flags) or "ocr_required",
                )
                ocr.save_result(db, ocr_res)
                all_ocr_results.append(ocr_res)
                if ocr_res.status == "COMPLETED":
                    new_status = "OCR_COMPLETED" if p.is_scanned else "OCR_FALLBACK_COMPLETED"
                    registry.update_extraction_status(p.document_id, p.version, new_status)
                    logger.info(
                        f"OCR COMPLETED for {p.document_id}@{p.version} p.{p.page_number} "
                        f"({ocr_res.language}, conf={ocr_res.mean_confidence}): {new_status}"
                    )
                elif ocr_res.status == "BLOCKED":
                    registry.update_extraction_status(p.document_id, p.version, "OCR_BLOCKED")
                    logger.warning(
                        f"OCR BLOCKED for {p.document_id}@{p.version} p.{p.page_number} ({ocr_res.language}): {ocr_res.error_message}"
                    )
                else:
                    registry.update_extraction_status(p.document_id, p.version, "OCR_FAILED")
                    logger.error(
                        f"OCR FAILED for {p.document_id}@{p.version} p.{p.page_number} ({ocr_res.language}): {ocr_res.error_message}"
                    )
            else:
                ents = extract_entities(
                    p.native_text,
                    document_id=p.document_id,
                    version=p.version,
                    page_number=p.page_number,
                    extraction_source="native_text",
                )
                save_entities(db, ents)
                all_entities.extend(ents)

                chunks = chunk_page_text(
                    p.native_text,
                    document_id=p.document_id,
                    version=p.version,
                    page_number=p.page_number,
                    extraction_source="native_text",
                )
                save_chunks(db, chunks)
                all_chunks.extend(chunks)

    # 5. Extract ALL 5 one-page private client PDFs
    for meta in dm["private_matter_documents"]:
        rel_path = meta["path"]
        pages = extract_pdf_pages(
            resolve_data_path(rel_path),
            document_id=meta["document_id"],
            version=meta["version_id"],
            language=meta.get("language", "en"),
            pages=[1],
        )
        registry.save_pages(pages)
        all_extracted_pages.extend(pages)

        for p in pages:
            if not p.requires_ocr:
                ents = extract_entities(
                    p.native_text,
                    document_id=p.document_id,
                    version=p.version,
                    page_number=p.page_number,
                    extraction_source="native_text",
                )
                save_entities(db, ents)
                all_entities.extend(ents)

                chunks = chunk_page_text(
                    p.native_text,
                    document_id=p.document_id,
                    version=p.version,
                    page_number=p.page_number,
                    extraction_source="native_text",
                )
                save_chunks(db, chunks)
                all_chunks.extend(chunks)

    conflicts = registry.detect_version_conflicts()
    page_summary = summarize_pages(all_extracted_pages)
    ocr_status_counts = dict(Counter(r.status for r in all_ocr_results))
    entity_type_counts = dict(sorted(Counter(e.entity_type for e in all_entities).items()))
    doc_status_counts = dict(
        sorted(Counter(d["extraction_status"] for d in registry.list_documents()).items())
    )

    summary: dict[str, Any] = {
        "pdfs_discovered_total": len(all_discovered),
        "pdfs_discovered_raw": len(discovered_raw),
        "pdfs_discovered_client": len(discovered_matters),
        "discovered_files": [d.__dict__ for d in all_discovered],
        "registry_stats": registry.get_stats(),
        "document_extraction_statuses": doc_status_counts,
        "duplicates_detected": registry.get_duplicates(),
        "version_conflicts": conflicts,
        "page_extraction_summary": page_summary,
        "ocr_status_counts": ocr_status_counts,
        "ocr_details": [
            {
                "document_id": r.document_id,
                "version": r.version,
                "page_number": r.page_number,
                "language": r.language,
                "status": r.status,
                "error_message": r.error_message,
            }
            for r in all_ocr_results
        ],
        "entity_counts_by_type": entity_type_counts,
        "total_entities": len(all_entities),
        "total_chunks": len(all_chunks),
        "registration_outcomes": registration_outcomes,
        "tesseract_available": ocr.check_availability("eng").available,
    }

    (out_dir / "stage02_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out_dir / "extracted_pages_metadata.json").write_text(
        serialize_pages_json(all_extracted_pages), encoding="utf-8"
    )
    logger.info(
        f"Stage 02 complete: {len(all_discovered)} PDFs discovered, "
        f"{page_summary['pages_extracted']} required pages extracted, "
        f"{page_summary['pages_requiring_ocr']} pages require OCR, "
        f"{ocr_status_counts.get('COMPLETED', 0)} OCR completed, "
        f"{len(all_chunks)} chunks, {len(all_entities)} entities."
    )
    return summary


if __name__ == "__main__":
    result = run_stage02()
    print(json.dumps({k: result[k] for k in (
        "pdfs_discovered_total",
        "registry_stats",
        "document_extraction_statuses",
        "page_extraction_summary",
        "ocr_status_counts",
        "entity_counts_by_type",
        "total_entities",
        "total_chunks",
        "version_conflicts",
    )}, indent=2, ensure_ascii=False))
