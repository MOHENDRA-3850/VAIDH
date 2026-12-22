"""Build clean, verified VAIDH_Code_Submission.zip (SUB-03) with zero bloat or secrets.

Includes:
- Source code (`vaidh/`, `app/`, `configs/`, `scripts/`, `tests/`)
- Frontend source + prebuilt `frontend/dist/` (NO `node_modules/`)
- `README.md`, `requirements.txt`, `requirements-lock.txt`, `TECHNICAL_REPORT.md`,
  `VAIDH_Technical_Report.pdf`, `DEMO_VIDEO_SCRIPT.md`, `HANDWRITTEN_ANSWERS_REFERENCE.md`,
  all Stage 00–09 reports & architecture docs
- Key reproducible artifacts: `65` human-reviewed pairs (`v3_human_reviewed`), evaluation JSONs,
  logs, Stage 04 graph files, Stage 06/07/08/09 reports & screenshots (NO bulky `.safetensors`
  model weights, NO `.venv`, NO `node_modules`, NO `__pycache__`, NO raw uploads).
"""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_ZIP = ROOT / "VAIDH_Code_Submission.zip"

EXCLUDE_DIRS = {
    ".venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".git",
    "uploads",
    "models",  # omit bulky multi-100MB .safetensors weights; documented in README.md
    "backup_frontend_v2",  # omit rollback snapshot from distributable ZIP
}
EXCLUDE_EXTS = {
    ".pyc",
    ".pyo",
    ".safetensors",
    ".bin",
    ".pt",
    ".pth",
    ".env",
    ".zip",
    ".pkl",  # BM25 pickle rebuilt deterministically by run_stage03.py
}
EXCLUDE_FILES = {
    "workspace_vaidh.db",
    "vaidh.db",
    "faiss.index",  # 9.5 MB index rebuilt cleanly by run_stage03.py
    "retrieval_chunks.jsonl",  # 12 MB chunk cache rebuilt by run_stage03.py
}

INCLUDE_ROOT_EXTS = {".md", ".txt", ".pdf"}
INCLUDE_SUBDIRS = ("vaidh", "app", "configs", "scripts", "tests", "frontend", "artifacts", "logs")


def _should_skip(rel: Path) -> bool:
    parts = set(rel.parts)
    if parts & EXCLUDE_DIRS:
        return True
    if rel.suffix.lower() in EXCLUDE_EXTS:
        return True
    if rel.name in EXCLUDE_FILES:
        return True
    if "stage05" in parts and "v2_ai_assisted" in parts:
        # Omit large intermediate v2 artifacts to keep ZIP focused on v3 final submission
        return rel.suffix.lower() not in {".json", ".md"}
    return False


def main() -> None:
    if OUT_ZIP.exists():
        OUT_ZIP.unlink()

    added: list[str] = []
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        # Root docs & configs
        for item in sorted(ROOT.iterdir()):
            if item.is_file() and item.suffix.lower() in INCLUDE_ROOT_EXTS:
                zf.write(item, arcname=item.name)
                added.append(item.name)

        # Selected subdirectories
        for sub in INCLUDE_SUBDIRS:
            sub_dir = ROOT / sub
            if not sub_dir.is_dir():
                continue
            for p in sorted(sub_dir.rglob("*")):
                if not p.is_file():
                    continue
                rel = p.relative_to(ROOT)
                if _should_skip(rel):
                    continue
                zf.write(p, arcname=rel.as_posix())
                added.append(rel.as_posix())

    # Integrity & hygiene verification
    with zipfile.ZipFile(OUT_ZIP, "r") as zf:
        bad = zf.testzip()
        names = set(zf.namelist())
        assert bad is None, f"Corrupt member in ZIP: {bad}"
        forbidden = [
            n for n in names
            if ".venv/" in n or "node_modules/" in n or n.endswith(".safetensors") or n.endswith(".env")
        ]
        assert not forbidden, f"Forbidden files found: {forbidden[:5]}"
        for must in (
            "README.md",
            "VAIDH_Technical_Report.pdf",
            "requirements.txt",
            "vaidh/api/server.py",
            "frontend/dist/index.html",
            "artifacts/stage05/dataset/v3_human_reviewed/train_pairs_v3.jsonl",
            "artifacts/stage05/dataset/v3_human_reviewed/val_pairs_v3.jsonl",
            "artifacts/stage08/task5_perf_before_after.json",
            "artifacts/stage09/redesign_screenshots/03_court_completed.png",
            "artifacts/stage09/mobile_screenshots/01_mobile_hero_court_390x844.png",
            "artifacts/stage09/redesign_qa.json",
            "artifacts/stage09/refinement_screenshots/09_ashoka_complete.png",
            "artifacts/stage09/refinement_qa.json",
            "STAGE09_REFINEMENT_REPORT.md",
            "artifacts/stage09/particle_corrections/12_ashoka_2d_complete.png",
            "artifacts/stage09/particle_corrections/qa_results.json",
            "PARTICLE_ACCURACY_REPORT.md",
            "PARTICLE_INTERACTION_QA.md",
            "artifacts/stage09/cinematic_scroll/screenshots/01_chamber_ashoka_opening.png",
            "artifacts/stage09/cinematic_scroll/screenshots/06_chamber_vaidh_reveal.png",
            "artifacts/stage09/cinematic_scroll/screenshots/13_brand_identity_sheet.png",
            "STAGE09_CINEMATIC_SCROLL_REPORT.md",
            "VAIDH_BRAND_IDENTITY_REPORT.md",
            "frontend/public/assets/brand/vaidh-favicon.svg",
        ):
            assert must in names, f"Missing required file in ZIP: {must}"

    size_mb = os.path.getsize(OUT_ZIP) / (1024 * 1024)
    print(f"ZIP built & verified -> {OUT_ZIP.name}")
    print(f"Files: {len(added)} | Size: {size_mb:.2f} MiB | testzip(): OK | forbidden: 0")


if __name__ == "__main__":
    main()
