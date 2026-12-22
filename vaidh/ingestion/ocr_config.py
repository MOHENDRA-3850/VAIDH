"""Graceful Tesseract OCR detection and language-pack availability module."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from configs.settings import (
    COMMON_WINDOWS_TESSERACT_PATHS,
    REQUIRED_OCR_LANGUAGES,
    TESSERACT_CMD,
)


@dataclass(frozen=True)
class TesseractStatus:
    """Snapshot of local Tesseract executable and language-pack availability."""

    available: bool
    executable: str | None
    version: str | None
    languages: tuple[str, ...]
    missing_languages: tuple[str, ...]
    error: str | None = None

    def supports(self, language: str) -> bool:
        """Return True only if Tesseract is installed and has the requested tessdata."""
        return self.available and language in self.languages


def detect_tesseract_executable() -> Path | None:
    """Locate Tesseract via env override, PATH, or standard Windows install paths."""
    if TESSERACT_CMD:
        candidate = Path(TESSERACT_CMD)
        if candidate.is_file():
            return candidate
    on_path = shutil.which("tesseract")
    if on_path:
        return Path(on_path)
    for candidate in COMMON_WINDOWS_TESSERACT_PATHS:
        if candidate.is_file():
            return candidate
    return None


def inspect_tesseract(required_languages: tuple[str, ...] = REQUIRED_OCR_LANGUAGES) -> TesseractStatus:
    """Inspect Tesseract installation and tessdata without crashing if missing."""
    exe = detect_tesseract_executable()
    if exe is None:
        return TesseractStatus(
            available=False,
            executable=None,
            version=None,
            languages=(),
            missing_languages=required_languages,
            error=(
                "Tesseract executable not found. Install Tesseract OCR (with 'eng' and 'hin' "
                "tessdata) or set TESSERACT_CMD to tesseract.exe."
            ),
        )

    try:
        ver_proc = subprocess.run(
            [str(exe), "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )
        version_line = (ver_proc.stdout or ver_proc.stderr).splitlines()[0].strip() if (
            ver_proc.stdout or ver_proc.stderr
        ) else "unknown"

        lang_proc = subprocess.run(
            [str(exe), "--list-langs"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )
        raw_lines = [ln.strip() for ln in lang_proc.stdout.splitlines() if ln.strip()]
        langs = tuple(
            ln for ln in raw_lines if not ln.lower().startswith("list of available languages")
        )
        missing = tuple(lang for lang in required_languages if lang not in langs)
        return TesseractStatus(
            available=True,
            executable=str(exe),
            version=version_line,
            languages=langs,
            missing_languages=missing,
            error=(
                f"Missing tessdata language pack(s): {', '.join(missing)}"
                if missing
                else None
            ),
        )
    except Exception as exc:  # pragma: no cover - defensive runtime check
        return TesseractStatus(
            available=False,
            executable=str(exe),
            version=None,
            languages=(),
            missing_languages=required_languages,
            error=f"Failed to execute Tesseract at {exe}: {exc}",
        )
