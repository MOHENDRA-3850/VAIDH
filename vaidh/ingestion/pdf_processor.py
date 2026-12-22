"""PyMuPDF-based PDF discovery and page-level native text extraction pipeline.

Preserves:
- Exact Unicode characters including ligatures (e.g., U+FB01 'ﬁ') and Devanagari.
- Physical 1-based PDF viewer page numbers.
- Original PDF files strictly untouched (read-only access).

Flags:
- Empty pages
- Suspiciously short pages
- Scanned / image-only pages
- Corrupted text layers (e.g., legacy Devanagari CMap swaps or replacement glyphs)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymupdf

from vaidh.utils.errors import VaidhOperationError
from vaidh.utils.hashing import sha256_file, sha256_text

SUSPICIOUS_SHORT_THRESHOLD = 40  # non-whitespace characters


@dataclass(frozen=True)
class PDFDiscoveryRecord:
    """Read-only file-level metadata discovered for a PDF without mutating it."""

    path: str
    filename: str
    byte_size: int
    sha256: str
    page_count: int


@dataclass(frozen=True)
class ExtractedPage:
    """Exact page-level native extraction record and quality diagnostics."""

    document_id: str
    version: str
    page_number: int  # physical 1-based viewer page number
    extraction_method: str  # 'native_text' | 'ocr_required'
    native_text: str
    char_count: int
    stripped_char_count: int
    word_count: int
    image_count: int
    is_empty: bool
    is_suspicious_short: bool
    is_scanned: bool
    is_corrupted_text: bool
    requires_ocr: bool
    ocr_status: str  # 'NOT_REQUIRED' | 'PENDING' | 'BLOCKED' | 'COMPLETED'
    quality_flags: tuple[str, ...]
    text_sha256: str


def detect_text_corruption(text: str, language: str = "en") -> tuple[bool, list[str]]:
    """Heuristic check for garbled/corrupted PDF text layers without altering text.

    Detects:
    - Unicode replacement character U+FFFD or excessive private-use code points.
    - Devanagari legacy CMap corruption (specifically short-i matra 'ि' U+093F
      appearing at the start of a word or isolated — impossible in valid Devanagari
      spelling, observed on India Code Hindi PDFs).
    """
    flags: list[str] = []
    if not text:
        return False, flags

    stripped = text.strip()
    if not stripped:
        return False, flags

    if "\ufffd" in text:
        flags.append("contains_replacement_char_fffd")

    pua_count = sum(1 for ch in text if 0xE000 <= ord(ch) <= 0xF8FF)
    if pua_count / max(len(stripped), 1) > 0.02:
        flags.append("excessive_private_use_chars")

    if language.lower().startswith("hi"):
        tokens = stripped.split()
        # In valid Unicode Devanagari, U+093F ('ि') is a dependent vowel sign that
        # follows a consonant; it MUST NEVER begin a word token.
        bad_i_matra = sum(1 for tok in tokens if tok.lstrip("([{\"'“‘").startswith("\u093f"))
        if len(tokens) >= 10 and (bad_i_matra / len(tokens)) >= 0.05:
            flags.append(
                f"corrupted_devanagari_cmap_leading_i_matra:{bad_i_matra}/{len(tokens)}"
            )

    return bool(flags), flags


def _validate_and_open_pdf(path: Path) -> pymupdf.Document:
    """Validate path existence, `.pdf` suffix, and PyMuPDF readability."""
    if not path.is_file():
        raise FileNotFoundError(f"PDF file not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise VaidhOperationError(
            step="pdf_validate",
            error_type="UnsupportedFileType",
            message=f"Unsupported file type '{path.suffix or 'none'}'; expected '.pdf'.",
            recoverable=False,
            details={"filename": path.name},
        )
    try:
        return pymupdf.open(path)
    except Exception as exc:
        raise VaidhOperationError(
            step="pdf_open",
            error_type=type(exc).__name__,
            message=f"PDF file '{path.name}' is corrupted or unreadable.",
            recoverable=False,
            details={"filename": path.name},
        ) from exc


def discover_pdf(pdf_path: str | Path, *, display_path: str | None = None) -> PDFDiscoveryRecord:
    """Inspect a PDF read-only to gather page count, byte size, and SHA-256."""
    path = Path(pdf_path)
    with _validate_and_open_pdf(path) as doc:
        page_count = doc.page_count
    digest = sha256_file(path)
    return PDFDiscoveryRecord(
        path=display_path or str(path),
        filename=path.name,
        byte_size=path.stat().st_size,
        sha256=digest,
        page_count=page_count,
    )


def discover_pdfs_in_dir(
    directory: str | Path,
    *,
    relative_to: str | Path | None = None,
) -> list[PDFDiscoveryRecord]:
    """Recursively discover all `.pdf` files under `directory` in deterministic order."""
    base = Path(directory)
    rel_base = Path(relative_to).resolve() if relative_to else None
    records: list[PDFDiscoveryRecord] = []
    for pdf_path in sorted(base.rglob("*.pdf")):
        disp = pdf_path.resolve().relative_to(rel_base).as_posix() if rel_base else str(pdf_path)
        records.append(discover_pdf(pdf_path, display_path=disp))
    return records


def extract_pdf_pages(
    pdf_path: str | Path,
    *,
    document_id: str,
    version: str,
    language: str = "en",
    pages: list[int] | None = None,
    force_ocr: bool = False,
) -> list[ExtractedPage]:
    """Extract specified physical 1-based pages (or all pages) from a PDF via PyMuPDF.

    Does NOT modify the PDF, normalize ligatures, or strip whitespace from `native_text`.
    """
    path = Path(pdf_path)
    results: list[ExtractedPage] = []
    with _validate_and_open_pdf(path) as doc:
        target_pages = pages if pages is not None else list(range(1, doc.page_count + 1))
        for page_num in target_pages:
            if page_num < 1 or page_num > doc.page_count:
                raise IndexError(
                    f"Page {page_num} out of range for {path.name} (1..{doc.page_count})."
                )
            page = doc[page_num - 1]
            raw_text = page.get_text("text")  # exact native Unicode text incl. ligatures
            images = page.get_images(full=True)
            img_count = len(images)
            stripped_len = len(raw_text.strip())
            word_count = len(raw_text.split())

            flags: list[str] = []
            is_empty = stripped_len == 0
            is_short = (not is_empty) and (stripped_len < SUSPICIOUS_SHORT_THRESHOLD)
            is_scanned = is_empty and img_count > 0
            is_corrupted, corrupt_flags = detect_text_corruption(raw_text, language=language)

            if is_empty:
                flags.append("empty_native_text")
            if is_short:
                flags.append("suspiciously_short_text")
            if is_scanned:
                flags.append("scanned_image_only")
            if is_corrupted:
                flags.extend(corrupt_flags)
            if force_ocr:
                flags.append("policy_force_ocr")

            requires_ocr = force_ocr or is_scanned or is_corrupted or is_empty
            method = "ocr_required" if requires_ocr else "native_text"
            ocr_status = "PENDING" if requires_ocr else "NOT_REQUIRED"

            results.append(
                ExtractedPage(
                    document_id=document_id,
                    version=version,
                    page_number=page_num,
                    extraction_method=method,
                    native_text=raw_text,
                    char_count=len(raw_text),
                    stripped_char_count=stripped_len,
                    word_count=word_count,
                    image_count=img_count,
                    is_empty=is_empty,
                    is_suspicious_short=is_short,
                    is_scanned=is_scanned,
                    is_corrupted_text=is_corrupted,
                    requires_ocr=requires_ocr,
                    ocr_status=ocr_status,
                    quality_flags=tuple(flags),
                    text_sha256=sha256_text(raw_text),
                )
            )
    return results


def summarize_pages(pages: list[ExtractedPage]) -> dict[str, Any]:
    """Compute concise diagnostic stats for a list of ExtractedPage records."""
    return {
        "pages_extracted": len(pages),
        "native_ok_pages": sum(1 for p in pages if not p.requires_ocr),
        "empty_pages": sum(1 for p in pages if p.is_empty),
        "suspicious_short_pages": sum(1 for p in pages if p.is_suspicious_short),
        "scanned_pages": sum(1 for p in pages if p.is_scanned),
        "corrupted_text_pages": sum(1 for p in pages if p.is_corrupted_text),
        "pages_requiring_ocr": sum(1 for p in pages if p.requires_ocr),
        "total_chars": sum(p.char_count for p in pages),
        "total_words": sum(p.word_count for p in pages),
        "quality_flags_by_page": {
            f"{p.document_id}@{p.version}:p{p.page_number}": list(p.quality_flags)
            for p in pages
            if p.quality_flags
        },
    }


def serialize_pages_json(pages: list[ExtractedPage]) -> str:
    """Serialize extracted page stats (including flags) for inspection/logging."""
    rows = [
        {
            "document_id": p.document_id,
            "version": p.version,
            "page_number": p.page_number,
            "extraction_method": p.extraction_method,
            "char_count": p.char_count,
            "stripped_char_count": p.stripped_char_count,
            "word_count": p.word_count,
            "image_count": p.image_count,
            "is_empty": p.is_empty,
            "is_suspicious_short": p.is_suspicious_short,
            "is_scanned": p.is_scanned,
            "is_corrupted_text": p.is_corrupted_text,
            "requires_ocr": p.requires_ocr,
            "ocr_status": p.ocr_status,
            "quality_flags": list(p.quality_flags),
            "text_sha256": p.text_sha256,
        }
        for p in pages
    ]
    return json.dumps(rows, indent=2, ensure_ascii=False)
