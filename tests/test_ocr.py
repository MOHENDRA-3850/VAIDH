"""Stage 02 tests for Tesseract OCR detection, live execution, CER, persistence & failures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from configs.settings import SQLITE_DB_PATH
from vaidh.ingestion.document_registry import DocumentRegistry
from vaidh.ingestion.ocr_config import TesseractStatus, inspect_tesseract
from vaidh.ingestion.ocr_processor import OCRProcessor, resolve_ocr_language
from vaidh.ingestion.pdf_processor import extract_pdf_pages
from vaidh.storage.database import VaidhDatabase
from vaidh.utils.hashing import sha256_file
from vaidh.utils.metrics import character_error_rate
from vaidh.utils.paths import read_text_exact, resolve_data_path


def test_ocr_language_mapping() -> None:
    assert resolve_ocr_language("en") == "eng"
    assert resolve_ocr_language("eng") == "eng"
    assert resolve_ocr_language("hi") == "hin"
    assert resolve_ocr_language("hin") == "hin"


def test_tesseract_executable_and_languages_detected() -> None:
    status = inspect_tesseract(required_languages=("eng", "hin"))
    assert status.available is True
    assert status.executable is not None
    assert Path(status.executable).is_file()
    assert status.version is not None and "5." in status.version
    assert status.supports("eng") is True
    assert status.supports("hin") is True
    assert status.missing_languages == ()


def test_actual_ocr_on_controlled_scans_and_provenance() -> None:
    ocr = OCRProcessor(dpi=300)
    en_res = ocr.process_pdf_page(
        pdf_path=resolve_data_path("data/raw_pdfs/controlled_ocr_en_scan.pdf"),
        document_id="controlled-ocr-en",
        version="v1",
        page_number=1,
        language="en",
        source_reason="test_en_scan",
    )
    assert en_res.status == "COMPLETED"
    assert en_res.ocr_text is not None and len(en_res.ocr_text.strip()) > 50
    assert en_res.mean_confidence is not None and en_res.mean_confidence > 80.0
    assert en_res.language == "eng"
    assert en_res.page_number == 1
    assert en_res.dpi == 300
    assert en_res.provenance["tesseract_version"] is not None
    assert "preprocessing" in en_res.provenance
    assert "NOT" in en_res.ocr_text and "80,000" in en_res.ocr_text

    hi_res = ocr.process_pdf_page(
        pdf_path=resolve_data_path("data/raw_pdfs/controlled_ocr_hi_scan.pdf"),
        document_id="controlled-ocr-hi",
        version="v1",
        page_number=1,
        language="hi",
        source_reason="test_hi_scan",
    )
    assert hi_res.status == "COMPLETED"
    assert hi_res.ocr_text is not None and len(hi_res.ocr_text.strip()) > 50
    assert hi_res.mean_confidence is not None and hi_res.mean_confidence > 80.0
    assert hi_res.language == "hin"
    assert "नहीं" in hi_res.ocr_text and "80,000" in hi_res.ocr_text


def test_ocr_db_persistence_keeps_native_text_separate() -> None:
    assert SQLITE_DB_PATH.is_file()
    db = VaidhDatabase(SQLITE_DB_PATH)
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT document_id, page_number, language, status, ocr_text, mean_confidence, provenance_json "
            "FROM ocr_results ORDER BY document_id"
        ).fetchall()
        assert len(rows) == 3
        by_id = {r["document_id"]: r for r in rows}

        for doc_id in ("controlled-ocr-en", "controlled-ocr-hi", "statute-contract-source-hi"):
            row = by_id[doc_id]
            assert row["status"] == "COMPLETED"
            assert row["ocr_text"] is not None and len(row["ocr_text"].strip()) > 0
            assert row["mean_confidence"] is not None and row["mean_confidence"] > 0
            prov = json.loads(row["provenance_json"])
            assert prov["tesseract_available"] is True
            assert prov["physical_page"] == row["page_number"]

        # Native text of scanned pages must remain empty (never overwritten by OCR)
        scan_native = conn.execute(
            "SELECT native_text, ocr_status FROM document_pages WHERE document_id = 'controlled-ocr-en'"
        ).fetchone()
        assert scan_native["native_text"] == ""
        assert scan_native["ocr_status"] == "COMPLETED"

        # Native corrupted text of Hindi statute p.2 must remain preserved verbatim
        hi_native = conn.execute(
            "SELECT char_count, is_corrupted_text, ocr_status FROM document_pages "
            "WHERE document_id = 'statute-contract-source-hi' AND page_number = 2"
        ).fetchone()
        assert hi_native["char_count"] == 2967
        assert hi_native["is_corrupted_text"] == 1
        assert hi_native["ocr_status"] == "COMPLETED"


def test_cer_calculation_and_ground_truth_report() -> None:
    # Sanity check raw vs normalized CER
    assert abs(character_error_rate("hello\nworld", "hello  world", collapse_whitespace=False) - (2 / 11)) < 1e-9
    assert character_error_rate("hello\nworld", "hello  world", collapse_whitespace=True, nfc=True) == 0.0

    report_path = Path("artifacts/stage02/ocr_quality_report.json")
    assert report_path.is_file()
    rep = json.loads(report_path.read_text(encoding="utf-8"))

    # Verify exact ground-truth matching against read-only ocr_ground_truth.jsonl
    gt = {
        (json.loads(ln)["document_id"], int(json.loads(ln)["page"])): json.loads(ln)["reference_text"]
        for ln in read_text_exact(resolve_data_path("data/references/ocr_ground_truth.jsonl")).splitlines()
        if ln.strip()
    }
    by_id = {p["document_id"]: p for p in rep["pages"]}
    assert by_id["controlled-ocr-en"]["cer"]["status"] == "EVALUATED"
    assert by_id["controlled-ocr-hi"]["cer"]["status"] == "EVALUATED"
    assert by_id["statute-contract-source-hi"]["cer"]["status"] == "NOT EVALUATED"

    for doc_id in ("controlled-ocr-en", "controlled-ocr-hi"):
        p = by_id[doc_id]
        ref = gt[(doc_id, p["page_number"])]
        recomputed_raw = character_error_rate(ref, p["ocr_text"], collapse_whitespace=False, nfc=False)
        recomputed_norm = character_error_rate(ref, p["ocr_text"], collapse_whitespace=True, nfc=True)
        assert abs(recomputed_raw - p["cer"]["raw"]["cer"]) < 1e-12
        assert abs(recomputed_norm - p["cer"]["normalized"]["cer"]) < 1e-12


def test_failure_handling_when_tesseract_unavailable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import vaidh.ingestion.ocr_processor as ocr_mod

    monkeypatch.setattr(
        ocr_mod,
        "inspect_tesseract",
        lambda required_languages=("eng",): TesseractStatus(
            available=False,
            executable=None,
            version=None,
            languages=(),
            missing_languages=required_languages,
            error="Simulated missing Tesseract executable",
        ),
    )
    ocr = OCRProcessor(dpi=300)
    scan_path = resolve_data_path("data/raw_pdfs/controlled_ocr_en_scan.pdf")
    res = ocr.process_pdf_page(
        pdf_path=scan_path,
        document_id="controlled-ocr-en",
        version="v1",
        page_number=1,
        language="en",
    )
    assert res.status == "BLOCKED"
    assert res.ocr_text is None
    assert res.mean_confidence is None

    db = VaidhDatabase(tmp_path / "blocked.db")
    reg = DocumentRegistry(db)
    reg.register_document(
        document_id="controlled-ocr-en",
        version="v1",
        matter_id=None,
        client_id=None,
        document_type="public_raw_pdf",
        scope="shared_public",
        original_filename=scan_path.name,
        source_path="data/raw_pdfs/controlled_ocr_en_scan.pdf",
        sha256=sha256_file(scan_path),
        language="en",
        page_count=1,
        is_synthetic=True,
    )
    pages = extract_pdf_pages(
        scan_path, document_id="controlled-ocr-en", version="v1", language="en", pages=[1], force_ocr=True
    )
    reg.save_pages(pages)
    ocr.save_result(db, res)
    with db.connect() as conn:
        row = conn.execute("SELECT status, ocr_text FROM ocr_results").fetchone()
        assert row["status"] == "BLOCKED"
        assert row["ocr_text"] is None


def test_failure_handling_when_language_pack_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    import vaidh.ingestion.ocr_processor as ocr_mod

    monkeypatch.setattr(
        ocr_mod,
        "inspect_tesseract",
        lambda required_languages=("hin",): TesseractStatus(
            available=True,
            executable=r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            version="tesseract v5.5.3.20260724",
            languages=("eng",),
            missing_languages=("hin",),
            error="Missing tessdata language pack(s): hin",
        ),
    )
    ocr = OCRProcessor(dpi=300)
    res = ocr.process_pdf_page(
        pdf_path=resolve_data_path("data/raw_pdfs/controlled_ocr_hi_scan.pdf"),
        document_id="controlled-ocr-hi",
        version="v1",
        page_number=1,
        language="hi",
    )
    assert res.status == "BLOCKED"
    assert res.ocr_text is None
    assert "hin" in (res.error_message or "")
