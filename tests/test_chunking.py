"""Stage 02 tests for deterministic chunking offsets and rule-based NER offsets."""

from __future__ import annotations

from vaidh.ingestion.chunker import chunk_page_text
from vaidh.ingestion.ner import extract_entities
from vaidh.ingestion.pdf_processor import extract_pdf_pages
from vaidh.utils.paths import resolve_data_path


def test_chunker_exact_offsets_and_determinism_on_client_pdf() -> None:
    page = extract_pdf_pages(
        resolve_data_path("data/matters/matter-a/petition.pdf"),
        document_id="matter-a-petition",
        version="v1",
        language="en",
        pages=[1],
    )[0]
    c1 = chunk_page_text(
        page.native_text,
        document_id="matter-a-petition",
        version="v1",
        page_number=1,
        max_words=80,
    )
    c2 = chunk_page_text(
        page.native_text,
        document_id="matter-a-petition",
        version="v1",
        page_number=1,
        max_words=80,
    )
    assert len(c1) >= 1
    assert [c.chunk_id for c in c1] == [c.chunk_id for c in c2]

    prev_end = -1
    for c in c1:
        assert page.native_text[c.offset_start : c.offset_end] == c.text
        assert c.page_number == 1
        assert c.offset_start >= prev_end
        prev_end = c.offset_end


def test_ner_exact_offsets_and_real_entities_only() -> None:
    page = extract_pdf_pages(
        resolve_data_path("data/matters/matter-a/response_v1.pdf"),
        document_id="matter-a-response",
        version="v1",
        language="en",
        pages=[1],
    )[0]
    entities = extract_entities(
        page.native_text,
        document_id="matter-a-response",
        version="v1",
        page_number=1,
    )
    assert len(entities) > 0
    for ent in entities:
        assert page.native_text[ent.offset_start : ent.offset_end] == ent.exact_text
        assert ent.page_number == 1
        assert ent.document_id == "matter-a-response"

    by_type_text = {(e.entity_type, e.exact_text) for e in entities}
    assert ("AMOUNT", "INR 480,000") in by_type_text
    assert ("DATE", "28 March 2026") in by_type_text
    assert ("DOCUMENT_REF", "INV-2026-017") in by_type_text
    assert ("DOCUMENT_REF", "PO-2026-17") in by_type_text
    assert ("DOCUMENT_REF", "TXN-CEDAR-17") in by_type_text
    assert ("DOCUMENT_REF", "A-CEDAR-741") in by_type_text


def test_ner_on_english_statute_page_31() -> None:
    page = extract_pdf_pages(
        resolve_data_path("data/raw_pdfs/statute-contract_source_en.pdf"),
        document_id="statute-contract-extract-source",
        version="download-snapshot",
        language="en",
        pages=[31],
    )[0]
    entities = extract_entities(
        page.native_text,
        document_id="statute-contract-extract-source",
        version="download-snapshot",
        page_number=31,
    )
    assert len(entities) > 0
    assert all(page.native_text[e.offset_start : e.offset_end] == e.exact_text for e in entities)
