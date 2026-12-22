"""Structured operational errors and privacy-safe diagnostic logging for VAIDH.

Implements Task 5 (`T5-04`): every handled failure records the failed step,
error type, safe user-facing message, recoverability flag, and whether a
degraded fallback was used — without leaking private Client A/B text or
fabricating answers.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from configs.settings import LOGS_DIR

DEFAULT_DIAGNOSTICS_LOG: Path = LOGS_DIR / "diagnostics.jsonl"

# Conservative redaction rules for outward-facing error traces and diagnostic logs.
_PRIVATE_MARKER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bA-CEDAR-741\b", re.IGNORECASE),
    re.compile(r"\bB-LOTUS-963\b", re.IGNORECASE),
    re.compile(r"\bMalabar\s+Trading\b", re.IGNORECASE),
    re.compile(r"\bCoastal\s+Devices\b", re.IGNORECASE),
    re.compile(r"\bAster\s+Components\b", re.IGNORECASE),
    re.compile(r"\bHorizon\s+Assemblies\b", re.IGNORECASE),
    re.compile(r"\b(?:INR|Rs\.?)\s*210,?000\b", re.IGNORECASE),
)


def sanitize_error_text(text: str) -> str:
    """Redact known private client identifiers/values from outward-facing error strings."""
    cleaned = str(text)
    for pat in _PRIVATE_MARKER_PATTERNS:
        cleaned = pat.sub("[REDACTED_PRIVATE_VALUE]", cleaned)
    return cleaned


class VaidhOperationError(RuntimeError):
    """Typed, structured exception for traceable VAIDH pipeline failures."""

    def __init__(
        self,
        *,
        step: str,
        error_type: str,
        message: str,
        recoverable: bool = False,
        fallback_used: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.step = step
        self.error_type = error_type
        self.safe_message = sanitize_error_text(message)
        self.recoverable = bool(recoverable)
        self.fallback_used = fallback_used
        self.details = {
            k: sanitize_error_text(v) if isinstance(v, str) else v
            for k, v in (details or {}).items()
        }
        super().__init__(f"[{self.step}:{self.error_type}] {self.safe_message}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "step": self.step,
            "error_type": self.error_type,
            "message": self.safe_message,
            "recoverable": self.recoverable,
            "fallback_used": self.fallback_used,
            "details": self.details,
        }


def record_diagnostic(
    *,
    step: str,
    status: str,
    error_type: str | None = None,
    message: str = "",
    recoverable: bool = False,
    fallback_used: str | None = None,
    details: dict[str, Any] | None = None,
    log_path: str | Path | None = None,
) -> dict[str, Any]:
    """Append a structured, privacy-sanitized diagnostic event to JSONL."""
    target = Path(log_path) if log_path is not None else DEFAULT_DIAGNOSTICS_LOG
    target.parent.mkdir(parents=True, exist_ok=True)
    event: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "step": step,
        "status": status,
        "error_type": error_type,
        "message": sanitize_error_text(message),
        "recoverable": bool(recoverable),
        "fallback_used": fallback_used,
        "details": {
            k: sanitize_error_text(v) if isinstance(v, str) else v
            for k, v in (details or {}).items()
        },
    }
    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event
