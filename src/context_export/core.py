from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
import tomllib
from .ignore import IgnoreMatcher, to_rel_posix


@dataclass(frozen=True)
class Config:
    exclude_from_dir_list: tuple[str, ...] = (
        ".git",
        ".venv",
        "__pycache__",
        ".pytest_cache",
    )
    important_files: tuple[str, ...] = ()
    # later: include_globs, exclude_globs, respect_gitignore, verbosity, etc.


@dataclass(slots=True)
class SelectionContext:
    root: Path
    config: Config
    respect_gitignore: bool = False
    gitignore_patterns: tuple[str, ...] = ()


def discover_all_files(ctx: SelectionContext) -> list[Path]:
    """
    Discover all files under the project root (no filtering besides is_file()).
    Returns absolute Paths.
    """
    files: list[Path] = []
    for p in ctx.root.rglob("*"):
        if p.is_file():
            files.append(p)
    return files


def filter_excluded_dirs(ctx: SelectionContext, paths: Iterable[Path]) -> list[Path]:
    """
    Filter out any file paths that pass through excluded directories.
    Uses directory *names* (path parts), not glob patterns.
    """
    excluded = set(ctx.config.exclude_from_dir_list)
    out: list[Path] = []
    for p in paths:
        # If any excluded directory name appears in the path parts, skip.
        if any(part in excluded for part in p.parts):
            continue
        out.append(p)
    return out


def apply_include_exclude_patterns(
    ctx: SelectionContext,
    paths: Iterable[Path],
) -> list[Path]:
    """
    Placeholder for future include/exclude glob logic.
    For now it is a no-op so the pipeline structure is in place.
    """
    return list(paths)


def filter_gitignored_files(ctx: SelectionContext, paths: Iterable[Path]) -> list[Path]:
    """ """
    if not ctx.gitignore_patterns:
        return list(paths)

    matcher = IgnoreMatcher.from_patterns(ctx.gitignore_patterns)

    out: list[Path] = []
    for p in paths:
        rel_posix = to_rel_posix(ctx.root, p)
        if matcher.is_ignored(rel_posix):
            continue
        out.append(p)
    return out


def merge_important_files(
    ctx: SelectionContext,
    selected: Iterable[Path],
    important: Iterable[Path],
) -> list[Path]:
    """
    Merge selected files with important files, deduplicate, and return a stable
    deterministic order (sorted by relative path from project root when possible).
    """
    # Deduplicate by resolved absolute path to avoid duplicates via different spellings.
    merged: dict[Path, Path] = {}

    def add(p: Path) -> None:
        try:
            key = p.resolve()
        except Exception:
            key = p
        merged[key] = p

    for p in selected:
        add(p)
    for p in important:
        add(p)

    # Sort deterministically: prefer relative-to-root string when possible
    def sort_key(p: Path) -> str:
        try:
            return str(p.relative_to(ctx.root))
        except Exception:
            return str(p)

    return sorted(merged.values(), key=sort_key)


def resolve_important_files(ctx: SelectionContext) -> list[Path]:
    """
    Resolve important files from config to absolute Paths (only existing files).
    """
    resolved: list[Path] = []
    for rel in ctx.config.important_files:
        p = (ctx.root / rel).resolve()
        if p.exists() and p.is_file():
            resolved.append(p)
    return resolved


def select_files(ctx: SelectionContext) -> list[Path]:
    """
    Main selection pipeline. Produces the final list of files that should appear
    in the FILE LIST section (and can also be reused for other modes later).
    """
    paths = discover_all_files(ctx)
    paths = filter_excluded_dirs(ctx, paths)

    if ctx.respect_gitignore:
        paths = filter_gitignored_files(ctx, paths)

    paths = apply_include_exclude_patterns(ctx, paths)

    important = resolve_important_files(ctx)
    paths = merge_important_files(ctx, paths, important)

    # merge_important_files already sorts, but keep this stable even if changed later
    return paths


def load_config(project_root: Path, filename: str = "context-export.toml") -> Config:
    """
    Load config from a TOML file in the project root.
    If it doesn't exist, return defaults.
    """
    cfg_path = project_root / filename
    if not cfg_path.exists():
        # IMPORTANT: don't print to stdout in library code; run() decides output.
        # You can add a verbose flag later to emit this to stderr.
        return Config()

    data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))

    section = data.get("context_export", {})
    exclude__from_dir_list = tuple(
        section.get("exclude_from_dir_list", Config.exclude_from_dir_list)
    )
    important_files = tuple(section.get("important_files", []))

    return Config(
        exclude_from_dir_list=exclude__from_dir_list, important_files=important_files
    )


def run(project_root: str | None = None) -> str:
    root = Path(project_root or ".").resolve()
    cfg = load_config(root)
    ctx = SelectionContext(root=root, config=cfg)

    lines: list[str] = []
    lines.append("=== PROJECT ROOT ===")
    lines.append(str(root))
    lines.append("")
    lines.append("=== FILE LIST (RELATIVE TO PROJECT ROOT) ===")
    lines.append("")

    selected_files = select_files(ctx)
    for path in selected_files:
        lines.append(str(path.relative_to(root)))

    important_file_paths = resolve_important_files(ctx)

    lines.append("")
    lines.append("=== IMPORTANT FILES (FROM CONFIG) ===")
    lines.append("")
    for path in important_file_paths:
        lines.append(str(path.relative_to(root)))

    lines.append("")
    lines.append("=== IMPORTANT FILE CONTENTS ===")
    lines.append("")

    # Reuse the already-resolved list so we don't do work twice.
    for path in important_file_paths:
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
