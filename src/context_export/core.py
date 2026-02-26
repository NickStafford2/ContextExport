from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class Config:
    exclude_dirs: tuple[str, ...] = (".git", ".venv", "__pycache__", ".pytest_cache")
    important_files: tuple[str, ...] = ()
    # later: include_globs, exclude_globs, respect_gitignore, verbosity, etc.


def load_config(project_root: Path, filename: str = "context-export.toml") -> Config:
    """
    Load config from a TOML file in the project root.
    If it doesn't exist, return defaults.
    """
    cfg_path = project_root / filename
    if not cfg_path.exists():
        print("No context-export.toml exists at", cfg_path)
        return Config()

    data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))

    section = data.get("context_export", {})
    exclude_dirs = tuple(section.get("exclude_dirs", Config.exclude_dirs))
    important_files = tuple(section.get("important_files", []))

    return Config(exclude_dirs=exclude_dirs, important_files=important_files)


def iter_project_files(
    project_root: Path, *, exclude_dirs: tuple[str, ...]
) -> list[Path]:
    """
    Return a sorted list of files under project_root, excluding any paths that
    pass through excluded directories.
    """
    files: list[Path] = []
    for path in project_root.rglob("*"):
        if not path.is_file():
            continue
        if any(excluded in path.parts for excluded in exclude_dirs):
            continue
        files.append(path)

    return sorted(files)


def resolve_important_file_paths(
    project_root: Path, important_files: tuple[str, ...]
) -> list[Path]:
    resolved: list[Path] = []
    for rel in important_files:
        p = (project_root / rel).resolve()
        if p.exists() and p.is_file():
            resolved.append(p)
    return resolved


def run(project_root: str | None = None) -> str:
    root = Path(project_root or ".").resolve()
    cfg = load_config(root)

    lines: list[str] = []
    lines.append("=== PROJECT ROOT ===")
    lines.append(str(root))
    lines.append("")
    lines.append("=== FILE LIST (RELATIVE TO PROJECT ROOT) ===")
    lines.append("")
    for path in iter_project_files(root, exclude_dirs=cfg.exclude_dirs):
        lines.append(str(path.relative_to(root)))

    important_file_paths = resolve_important_file_paths(root, cfg.important_files)

    lines.append("")
    lines.append("=== IMPORTANT FILES (FROM CONFIG) ===")
    lines.append("")
    for path in important_file_paths:
        lines.append(str(path.relative_to(root)))

    lines.append("")
    lines.append("=== IMPORTANT FILE CONTENTS ===")
    lines.append("")

    for path in resolve_important_file_paths(root, cfg.important_files):
        rel = path.relative_to(root)

        lines.append(f"--- {rel} ---")
        lines.append("")

        try:
            content = path.read_text(encoding="utf-8")
        except Exception as e:
            content = f"[ERROR READING FILE: {e}]"

        lines.append(content)
        lines.append("")
    return "\n".join(lines)
