from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable
import tomllib
from .ignore import IgnoreMatcher, to_rel_posix


@dataclass(frozen=True)
class Config:
    exclude_from_dir_list: tuple[str, ...] = (
        ".git/",  # Note that this is hard excluded anyway. Just being clear
        ".venv/",
        "__pycache__/",
        ".pytest_cache/",
    )
    important_files: tuple[str, ...] = ()
    respect_gitignore: bool = True


@dataclass(slots=True)
class SelectionContext:
    root: Path
    config: Config
    respect_gitignore: bool = False
    gitignore_patterns: tuple[str, ...] = ()

    # symlink policy
    follow_symlink_dirs: bool = False
    include_symlink_files: bool = True
    skipped_symlink_dirs: list[tuple[Path, str | None]] = field(default_factory=list)


def discover_all_files(ctx: SelectionContext) -> list[Path]:
    """
    Discover all files under the project root.

    Policy:
    - Never descend into symlinked directories unless follow_symlink_dirs=True.
    - Optionally include symlinked files (handled here), but keep traversal safe.
    """
    root = ctx.root

    files: list[Path] = []

    # Use rglob but guard against symlink dirs by pruning.
    # pathlib doesn't give an easy prune hook, so we use os.walk.
    import os

    for dirpath, dirnames, filenames in os.walk(
        root, followlinks=ctx.follow_symlink_dirs
    ):
        dpath = Path(dirpath)

        if not ctx.follow_symlink_dirs:
            kept: list[str] = []
            for name in dirnames:
                p = dpath / name
                if p.is_symlink():
                    target: str | None = None
                    try:
                        target = str(p.resolve())
                    except Exception:
                        target = None
                    ctx.skipped_symlink_dirs.append((p, target))
                    continue
                kept.append(name)
            dirnames[:] = kept

        for name in filenames:
            p = dpath / name

            if p.is_symlink():
                if not ctx.include_symlink_files:
                    continue
                if not is_inside_root(root, p):
                    # optional: record skipped symlink files later if you want
                    continue

            if p.is_file():
                files.append(p)

    return sorted(files)


def is_inside_root(root: Path, p: Path) -> bool:
    root_resolved = root.resolve()
    try:
        return p.resolve().is_relative_to(root_resolved)
    except Exception:
        return False


def build_exclude_matcher(ctx: SelectionContext) -> IgnoreMatcher:
    """
    Build the unified ignore matcher for directory listing exclusions.

    Semantics:
    - Always exclude .git (hard rule).
    - Apply config.exclude_from_dir_list as gitignore-style patterns.
    - Optionally apply discovered gitignore patterns if respect_gitignore is enabled.
    """
    patterns: list[str] = []

    # Hard rule: .git is always excluded (cannot be overridden by important_files)
    patterns.append(".git/")
    patterns.append(".git")  # for the rare case it appears as a file-like entry

    # Config patterns (gitignore-style)
    patterns.extend(ctx.config.exclude_from_dir_list)

    # Optional .gitignore patterns (gitignore-style)
    if ctx.respect_gitignore:
        patterns.extend(ctx.gitignore_patterns)

    return IgnoreMatcher.from_patterns(patterns)


def filter_ignored_files(ctx: SelectionContext, paths: Iterable[Path]) -> list[Path]:
    """
    Remove files ignored by the unified matcher (config excludes + optional gitignore excludes),
    using project-root-relative POSIX paths.
    """
    matcher = build_exclude_matcher(ctx)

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

    Rules:
    - Must exist, be a regular file, and be inside project root.
    - .git is always excluded (cannot be forced in).
    """
    root_resolved = ctx.root.resolve()

    resolved: list[Path] = []
    for rel in ctx.config.important_files:
        # Normalize the configured path to a posix-ish form for checks
        rel_str = str(rel).replace("\\", "/").lstrip("./")

        # Hard rule: never allow .git content
        if rel_str == ".git" or rel_str.startswith(".git/"):
            continue

        p = (ctx.root / rel).resolve()

        # Must be inside root (prevents ../ escapes and symlink escapes)
        try:
            if not p.is_relative_to(root_resolved):
                continue
        except AttributeError:
            # Shouldn't happen on 3.12+, but keep safe fallback
            try:
                p.relative_to(root_resolved)
            except Exception:
                continue

        if p.exists() and p.is_file():
            resolved.append(p)

    return resolved


def select_files(ctx: SelectionContext) -> list[Path]:
    """
    Main selection pipeline. Produces the final list of files that should appear
    in the FILE LIST section.
    """
    paths = discover_all_files(ctx)

    # Unified ignore semantics (gitignore-style patterns)
    paths = filter_ignored_files(ctx, paths)

    important = resolve_important_files(ctx)
    paths = merge_important_files(ctx, paths, important)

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
    exclude_from_dir_list = tuple(
        section.get("exclude_from_dir_list", Config.exclude_from_dir_list)
    )
    important_files = tuple(section.get("important_files", []))
    respect_gitignore = section.get("respect_gitignore", True)

    return Config(
        exclude_from_dir_list=exclude_from_dir_list,
        important_files=important_files,
        respect_gitignore=respect_gitignore,
    )


def load_root_gitignore_patterns(root: Path) -> tuple[str, ...]:
    gitignore = root / ".gitignore"
    if not gitignore.exists() or not gitignore.is_file():
        return ()
    try:
        lines = gitignore.read_text(encoding="utf-8").splitlines()
    except Exception:
        return ()
    return tuple(lines)


def run(project_root: str | None = None) -> str:
    root = Path(project_root or ".").resolve()
    cfg = load_config(root)
    gitignore_patterns = (
        load_root_gitignore_patterns(root) if cfg.respect_gitignore else ()
    )
    ctx = SelectionContext(
        root=root,
        config=cfg,
        respect_gitignore=cfg.respect_gitignore,
        gitignore_patterns=gitignore_patterns,
    )

    lines: list[str] = []
    lines.append("=== PROJECT ROOT ===")
    lines.append(str(root))
    lines.append("")
    lines.append("=== FILE LIST (RELATIVE TO PROJECT ROOT) ===")
    lines.append("")

    selected_files = select_files(ctx)
    for path in selected_files:
        lines.append(str(path.relative_to(root)))

    if ctx.skipped_symlink_dirs:
        lines.append("")
        lines.append("=== SKIPPED SYMLINK DIRECTORIES ===")
        lines.append("")
        for p, target in ctx.skipped_symlink_dirs:
            rel = p.relative_to(root)
            if target:
                lines.append(f"{rel} -> {target}")
            else:
                lines.append(f"{rel} -> [unresolved]")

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
