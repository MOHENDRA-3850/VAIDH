"""Stage 02 tests for PyMuPDF PDF ingestion, page stats, Unicode & ligature preservation."""

from __future__ import annotations

import json

from vaidh.ingestion.pdf_processor import (
    detect_text_corruption,
    discover_pdf,
    discover_pdfs_in_dir,
    extract_pdf_pages,
)
from vaidh.utils.hashing import sha256_file
from vaidh.utils.paths import read_text_exact, resolve_data_path


def test_discover_all_12_assignment_pdfs() -> None:
    root = resolve_data_path(".")
    raw = discover_pdfs_in_dir(root / "data" / "raw_pdfs", relative_to=root)
    matters = discover_pdfs_in_dir(root / "data" / "matters", relative_to=root)
    assert len(raw) == 7
    assert len(matters) == 5
    all_paths = {r.path for r in raw + matters}
    assert "data/raw_pdfs/statute_contract_source_hi_duplicate.pdf" in all_paths
    assert "data/matters/matter-a/response_v2.pdf" in all_paths


def test_pdf_sha256_matches_manifest() -> None:
    dm = json.loads(read_text_exact(resolve_data_path("data/document_manifest.json")))
    for entry in dm["public_raw_documents"] + dm["private_matter_documents"]:
        full_path = resolve_data_path(entry["path"])
        rec = discover_pdf(full_path, display_path=entry["path"])
        assert rec.sha256 == entry["sha256"]
        assert rec.sha256 == sha256_file(full_path)
        assert rec.page_count >= 1


def test_english_statute_page_31_native_extraction_and_page_boundary() -> None:
    pages = extract_pdf_pages(
        resolve_data_path("data/raw_pdfs/statute-contract_source_en.pdf"),
        document_id="statute-contract-extract-source",
        version="download-snapshot",
        language="en",
        pages=[31],
    )
    assert len(pages) == 1
    p = pages[0]
    assert p.page_number == 31
    assert p.extraction_method == "native_text"
    assert not p.is_empty
    assert not p.is_scanned
    assert not p.requires_ocr
    assert "not" in p.native_text.lower()
    assert p.word_count > 100


def test_hindi_statute_page_2_flags_corrupted_devanagari_cmap() -> None:
    pages = extract_pdf_pages(
        resolve_data_path("data/raw_pdfs/statute_contract_source_hi.pdf"),
        document_id="statute-contract-source-hi",
        version="download-snapshot",
        language="hi",
        pages=[2],
    )
    assert len(pages) == 1
    p = pages[0]
    assert p.page_number == 2
    assert p.image_count == 0
    assert not p.is_scanned
    assert p.is_corrupted_text is True
    assert p.requires_ocr is True
    assert any("corrupted_devanagari_cmap" in flag for flag in p.quality_flags)


def test_synthetic_scans_detected_as_image_only_scanned() -> None:
    for rel, doc_id, lang in [
        ("data/raw_pdfs/controlled_ocr_en_scan.pdf", "controlled-ocr-en", "en"),
        ("data/raw_pdfs/controlled_ocr_hi_scan.pdf", "controlled-ocr-hi", "hi"),
    ]:
        pages = extract_pdf_pages(
            resolve_data_path(rel),
            document_id=doc_id,
            version="v1",
            language=lang,
            pages=[1],
            force_ocr=True,
        )
        p = pages[0]
        assert p.is_empty is True
        assert p.image_count == 1
        assert p.is_scanned is True
        assert p.requires_ocr is True
        assert p.extraction_method == "ocr_required"


def test_unicode_ligature_preservation_matches_claim_checks_c08() -> None:
    pages = extract_pdf_pages(
        resolve_data_path("data/matters/matter-a/petition.pdf"),
        document_id="matter-a-petition",
        version="v1",
        language="en",
        pages=[1],
    )
    text = pages[0].native_text
    # U+FB01 ligature 'ﬁ' must remain intact (not silently normalized)
    assert "certi\ufb01cate" in text
    assert "INR 80,000" in text
    assert "does not state the date" in text

    # Cross-check exact C08 offset against native PyMuPDF text
    claims = [json.loads(ln) for ln in read_text_exact(resolve_data_path("data/references/claim_checks.jsonl")).splitlines() if ln.strip()]
    c08 = next(c for c in claims if c["claim_id"] == "C08")
    ev = c08["cited_evidence"]
    assert text[ev["offset_start"]:ev["offset_end"]] == ev["exact_text"]


def test_detect_text_corruption_catches_replacement_char() -> None:
    corrupted, flags = detect_text_corruption("Amount is INR \ufffd80,000", language="en")
    assert corrupted is True
    assert "contains_replacement_char_fffd" in flags
