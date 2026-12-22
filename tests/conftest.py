"""Pytest configuration for VAIDH."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

# Windows DLL load-order guard: load faiss before pymupdf/onnxruntime/torch
# to avoid 0xc0000008 (_swigfaiss DLL init failure) in mixed-library test sessions.
try:
    import faiss  # noqa: F401
except ImportError:
    pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
