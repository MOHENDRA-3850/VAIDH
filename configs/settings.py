"""Central configuration for VAIDH (Stage 01 foundation).

All paths are resolved dynamically without modifying the original read-only
assignment dataset. Override the dataset root anytime via VAIDH_DATA_ROOT.
"""

from __future__ import annotations

import os
import random
from pathlib import Path

# Windows OpenMP guard: prevents DLL init failure (0xc0000008) when faiss-cpu
# is imported after torch in the same Python process (verified in Stage 01).
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

# Project root: c:\Users\mohen\OneDrive\Desktop\VAIDH PROJECT
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent

# Candidate locations for the read-only Applied_AI_Student_Pack directory
DEFAULT_DATA_CANDIDATES: tuple[Path, ...] = (
    PROJECT_ROOT / "Applied_AI_Student_Pack",
    PROJECT_ROOT / "data" / "Applied_AI_Student_Pack",
    Path(
        r"C:\Users\mohen\.gemini\antigravity\brain"
        r"\b5403a30-2527-473e-8ca6-63e2d4f915c2\scratch\pack\Applied_AI_Student_Pack"
    ),
)

# Output directories (strictly separated from read-only assignment data)
ARTIFACTS_DIR: Path = PROJECT_ROOT / "artifacts"
LOGS_DIR: Path = PROJECT_ROOT / "logs"
CONFIGS_DIR: Path = PROJECT_ROOT / "configs"
SQLITE_DB_PATH: Path = ARTIFACTS_DIR / "vaidh.db"

# Reproducibility defaults
RANDOM_SEED: int = int(os.environ.get("VAIDH_SEED", "42"))

# Dataset expectations verified in Stage 00 (applied-ai-assessment-five-days-v13)
EXPECTED_DATASET_VERSION: str = "applied-ai-assessment-five-days-v13"
EXPECTED_CORPUS_RECORDS: int = 244
EXPECTED_CORPUS_WORDS: int = 1_000_000
EXPECTED_MEETING_SPLITS: dict[str, int] = {
    "train": 80,
    "dev": 10,
    "public_eval": 10,
}
EXPECTED_MEETING_SPAN_SPLITS: dict[str, int] = {
    "train": 3893,
    "dev": 316,
    "public_eval": 337,
}
EXPECTED_SEMANTIC_LABELS: tuple[str, ...] = (
    "OTHER",
    "FACT",
    "LEGAL_REFERENCE",
    "LEGAL_INTERPRETATION",
    "DOCUMENT_STATUS",
    "ACTION_ITEM",
    "DECISION",
    "RECOMMENDATION",
    "OPEN_QUESTION",
    "RISK",
    "SCHEDULED_EVENT",
    "DEADLINE",
)

# Tesseract OCR configuration (optional override via TESSERACT_CMD env var)
TESSERACT_CMD: str | None = os.environ.get("TESSERACT_CMD")
REQUIRED_OCR_LANGUAGES: tuple[str, ...] = ("eng", "hin")
COMMON_WINDOWS_TESSERACT_PATHS: tuple[Path, ...] = (
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    Path.home() / "AppData" / "Local" / "Programs" / "Tesseract-OCR" / "tesseract.exe",
)

# Planned pretrained model IDs (NOT downloaded during Stage 01)
DENSE_EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
RERANKER_BASE_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
MEETING_BASE_MODEL: str = "distilbert-base-uncased"

# Fixed evaluation constants
PASSAGE_OVERLAP_THRESHOLD: float = 0.30
RERANKER_CANDIDATE_POOL_SIZE: int = 20
RETRIEVAL_TOP_K: int = 5


def get_data_root() -> Path:
    """Resolve the read-only Applied_AI_Student_Pack directory."""
    env_root = os.environ.get("VAIDH_DATA_ROOT")
    if env_root:
        candidate = Path(env_root).expanduser().resolve()
        if candidate.is_dir():
            return candidate
        raise FileNotFoundError(
            f"VAIDH_DATA_ROOT is set to '{env_root}', but that directory does not exist."
        )
    for candidate in DEFAULT_DATA_CANDIDATES:
        if candidate.is_dir() and (candidate / "file_manifest.json").is_file():
            return candidate.resolve()
    searched = "\n  - ".join(str(p) for p in DEFAULT_DATA_CANDIDATES)
    raise FileNotFoundError(
        "Could not locate Applied_AI_Student_Pack. Set VAIDH_DATA_ROOT or place the "
        f"extracted folder in one of:\n  - {searched}"
    )


def set_global_seed(seed: int = RANDOM_SEED) -> int:
    """Set reproducible seeds for Python stdlib, NumPy, and PyTorch (when installed)."""
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    try:
        import numpy as np

        np.random.seed(seed)
    except ImportError:
        pass
    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass
    return seed
