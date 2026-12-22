"""OCR pipeline using pytesseract + Pillow + PyMuPDF rasterization.

STRICT HONESTY POLICY:
- If Tesseract or the required language pack ('eng'/'hin') is unavailable,
  this module returns status='BLOCKED' with ocr_text=None.
- It NEVER fabricates OCR output or marks scanned pages as successfully processed.
- OCR output is persisted in the dedicated `ocr_results` table, separate from
  native PDF text in `document_pages`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from vaidh.ingestion.ocr_config import TesseractStatus, inspect_tesseract
from vaidh.storage.database import VaidhDatabase

LANGUAGE_MAP: dict[str, str] = {
    "en": "eng",
    "eng": "eng",
    "hi": "hin",
    "hin": "hin",
}


def resolve_ocr_language(language: str) -> str:
    """Map ISO-2 or Tesseract language codes to Tesseract tessdata names."""
    code = language.strip().lower()
    if code in LANGUAGE_MAP:
        return LANGUAGE_MAP[code]
    return code


@dataclass(frozen=True)
class OCRPageResult:
    """Outcome of running (or blocking) OCR on a single physical PDF page."""

    document_id: str
    version: str
    page_number: int
    language: str
    engine: str
    status: str  # 'COMPLETED' | 'BLOCKED' | 'FAILED'
    ocr_text: str | None
    mean_confidence: float | None
    dpi: int
    provenance: dict[str, Any]
    error_message: str | None
    processed_timestamp: str


class OCRProcessor:
    """Per-page Tesseract OCR processor with graceful unavailability handling."""

    def __init__(self, dpi: int = 300) -> None:
        self.dpi = dpi

    def check_availability(self, language: str = "eng") -> TesseractStatus:
        """Inspect whether Tesseract is installed and supports `language`."""
        tess_lang = resolve_ocr_language(language)
        return inspect_tesseract(required_languages=(tess_lang,))

    def process_pdf_page(
        self,
        *,
        pdf_path: str | Path,
        document_id: str,
        version: str,
        page_number: int,
        language: str = "eng",
        source_reason: str = "ocr_requested",
    ) -> OCRPageResult:
        """Attempt OCR on one physical 1-based PDF page; mark BLOCKED if unavailable."""
        tess_lang = resolve_ocr_language(language)
        timestamp = datetime.now(timezone.utc).isoformat()
        status = inspect_tesseract(required_languages=(tess_lang,))
        provenance: dict[str, Any] = {
            "source_pdf": str(pdf_path),
            "physical_page": page_number,
            "requested_language": language,
            "tesseract_language": tess_lang,
            "trigger_reason": source_reason,
            "preprocessing": f"PyMuPDF rasterization at {self.dpi} DPI (no image filters)",
            "tesseract_available": status.available,
            "tesseract_executable": status.executable,
            "tesseract_version": status.version,
        }

        if not status.available:
            return OCRPageResult(
                document_id=document_id,
                version=version,
                page_number=page_number,
                language=tess_lang,
                engine="tesseract",
                status="BLOCKED",
                ocr_text=None,
                mean_confidence=None,
                dpi=self.dpi,
                provenance=provenance,
                error_message=status.error or "Tesseract executable is not installed.",
                processed_timestamp=timestamp,
            )

        if not status.supports(tess_lang):
            return OCRPageResult(
                document_id=document_id,
                version=version,
                page_number=page_number,
                language=tess_lang,
                engine="tesseract",
                status="BLOCKED",
                ocr_text=None,
                mean_confidence=None,
                dpi=self.dpi,
                provenance=provenance,
                error_message=(
                    f"Tesseract is installed but missing language pack '{tess_lang}'. "
                    f"Available: {', '.join(status.languages) or 'none'}"
                ),
                processed_timestamp=timestamp,
            )

        try:
            import io

            import pymupdf
            import pytesseract
            from PIL import Image

            pytesseract.pytesseract.tesseract_cmd = str(status.executable)
            with pymupdf.open(pdf_path) as doc:
                if page_number < 1 or page_number > doc.page_count:
                    raise IndexError(
                        f"Physical page {page_number} out of range (1..{doc.page_count})."
                    )
                pix = doc[page_number - 1].get_pixmap(dpi=self.dpi)
                img = Image.open(io.BytesIO(pix.tobytes("png")))

            ocr_text = pytesseract.image_to_string(img, lang=tess_lang)
            data = pytesseract.image_to_data(
                img, lang=tess_lang, output_type=pytesseract.Output.DICT
            )
            confidences: list[float] = []
            for conf_val, word_val in zip(data.get("conf", []), data.get("text", [])):
                if not str(word_val).strip():
                    continue
                try:
                    c = float(conf_val)
                    if c >= 0:
                        confidences.append(c)
                except (TypeError, ValueError):
                    continue
            mean_conf = (sum(confidences) / len(confidences)) if confidences else None
            provenance["ocr_word_count_with_conf"] = len(confidences)

            return OCRPageResult(
                document_id=document_id,
                version=version,
                page_number=page_number,
                language=tess_lang,
                engine="tesseract",
                status="COMPLETED",
                ocr_text=ocr_text,
                mean_confidence=mean_conf,
                dpi=self.dpi,
                provenance=provenance,
                error_message=None,
                processed_timestamp=timestamp,
            )
        except Exception as exc:
            return OCRPageResult(
                document_id=document_id,
                version=version,
                page_number=page_number,
                language=tess_lang,
                engine="tesseract",
                status="FAILED",
                ocr_text=None,
                mean_confidence=None,
                dpi=self.dpi,
                provenance=provenance,
                error_message=f"OCR execution failed: {exc}",
                processed_timestamp=timestamp,
            )

    @staticmethod
    def save_result(db: VaidhDatabase, result: OCRPageResult) -> None:
        """Persist OCR output (or BLOCKED/FAILED status) separately from native text."""
        with db.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO ocr_results (
                    document_id, version, page_number, language, engine, status,
                    ocr_text, mean_confidence, dpi, provenance_json, error_message,
                    processed_timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.document_id,
                    result.version,
                    result.page_number,
                    result.language,
                    result.engine,
                    result.status,
                    result.ocr_text,
                    result.mean_confidence,
                    result.dpi,
                    json.dumps(result.provenance, ensure_ascii=False),
                    result.error_message,
                    result.processed_timestamp,
                ),
            )
            conn.execute(
                """
                UPDATE document_pages
                   SET ocr_status = ?
                 WHERE document_id = ? AND version = ? AND page_number = ?
                """,
                (result.status, result.document_id, result.version, result.page_number),
            )
