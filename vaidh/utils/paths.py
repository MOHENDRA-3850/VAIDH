"""Safe path handling and exact UTF-8 read-only dataset helpers.

Guarantees:
- Original assignment dataset paths are resolved safely and never written to.
- Text is read verbatim as UTF-8 with newline='' so Unicode offsets stay exact.
"""

from __future__ import annotations

from pathlib import Path

from configs.settings import ARTIFACTS_DIR, LOGS_DIR, PROJECT_ROOT, get_data_root


def resolve_under(base_dir: str | Path, relative_path: str | Path) -> Path:
    """Resolve a relative path safely and reject directory traversal outside base_dir."""
    base = Path(base_dir).resolve()
    target = (base / relative_path).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise ValueError(
            f"Path traversal blocked: '{relative_path}' escapes '{base}'."
        ) from exc
    return target


def resolve_data_path(relative_path: str | Path) -> Path:
    """Resolve a read-only path inside Applied_AI_Student_Pack."""
    return resolve_under(get_data_root(), relative_path)


def assert_not_inside_data_root(path: str | Path) -> Path:
    """Refuse write targets located inside the read-only assignment dataset."""
    target = Path(path).resolve()
    try:
        data_root = get_data_root().resolve()
    except FileNotFoundError:
        return target
    try:
        target.relative_to(data_root)
        raise PermissionError(
            f"Refusing to write inside read-only dataset directory: {target}"
        )
    except ValueError:
        return target


def read_text_exact(path: str | Path) -> str:
    """Read UTF-8 text verbatim without newline translation or Unicode normalization."""
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8", newline="") as fh:
        return fh.read()


def ensure_output_dir(path: str | Path) -> Path:
    """Create a writable output directory strictly outside the original dataset."""
    target = assert_not_inside_data_root(path)
    target.mkdir(parents=True, exist_ok=True)
    return target


def get_project_paths() -> dict[str, Path]:
    """Return canonical VAIDH project directories."""
    return {
        "project_root": PROJECT_ROOT,
        "data_root": get_data_root(),
        "artifacts_dir": ARTIFACTS_DIR,
        "logs_dir": LOGS_DIR,
    }
