from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable
from .ignore import IgnoreMatcher, to_rel_posix
from .config import Config

import pathspec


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
    Faster discovery using os.scandir.

    Policy:
    - Never descend into symlinked directories unless follow_symlink_dirs=True.
    - Optionally include symlinked files (include_symlink_files=True).
    - Record skipped symlink dirs in ctx.skipped_symlink_dirs.
    """
    import os

    root = ctx.root
    files: list[Path] = []

    root_resolved = root.resolve()

    def is_inside_root_resolved(p: Path) -> bool:
        try:
            return p.resolve().is_relative_to(root_resolved)
        except Exception:
            return False

    def walk_dir(d: Path) -> None:
        try:
            with os.scandir(d) as it:
                for entry in it:
                    # Skip broken entries gracefully
                    try:
                        name = entry.name
                    except Exception:
                        continue

                    p = d / name

                    # Symlink handling first (so symlinked dirs are detected)
                    if entry.is_symlink():
                        # Is the symlink pointing to a directory?
                        try:
                            is_link_dir = entry.is_dir(follow_symlinks=True)
                        except OSError:
                            is_link_dir = False

                        if is_link_dir:
                            if not ctx.follow_symlink_dirs:
                                target: str | None
                                try:
                                    target = str(p.resolve())
                                except Exception:
                                    target = None
                                ctx.skipped_symlink_dirs.append((p, target))
                                continue

                            # follow_symlink_dirs=True: descend
                            walk_dir(p)
                            continue

                        # Otherwise it's a symlinked file (or something else),
                        # which is handled by the file logic below.

                    # Normal directory handling (non-symlink)
                    if entry.is_dir(follow_symlinks=False):
                        walk_dir(p)
                        continue

                    # File handling
                    if entry.is_file(follow_symlinks=False):
                        if entry.is_symlink():
                            if not ctx.include_symlink_files:
                                continue
                            # If it resolves outside root, skip
                            if not is_inside_root_resolved(p):
                                continue

                        files.append(p)
                        continue

                    # For other types (fifo, socket, etc.), ignore
        except PermissionError:
            # optional: you could record this later if you want
            return
        except FileNotFoundError:
            return

    walk_dir(root)

    # Keep the behavior you had: deterministic order from discovery.
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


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


def resolve_important_files(ctx: SelectionContext, all_files: list[Path]) -> list[Path]:
    """
    Resolve important files from config entries.

    Supports gitignore-style patterns (gitwildmatch). Returns existing regular files
    inside the project root, excluding anything inside .git (hard rule).
    """
    root_resolved = ctx.root.resolve()

    # Hard rule: never allow .git content, even via patterns.
    patterns = []
    for pat in ctx.config.important_files:
        pat_str = str(pat).replace("\\", "/").lstrip("./")
        if (
            pat_str == ".git"
            or pat_str.startswith(".git/")
            or pat_str.startswith(".git\\")
        ):
            continue
        patterns.append(pat_str)

    if not patterns:
        return []

    spec = pathspec.PathSpec.from_lines("gitwildmatch", patterns)

    # Match against all discovered files
    out: list[Path] = []
    for p in all_files:
        # must be inside root and a real file (discover_all_files already checks is_file())
        try:
            if not p.resolve().is_relative_to(root_resolved):
                continue
        except Exception:
            continue

        rel_posix = to_rel_posix(ctx.root, p)

        # hard rule again (defense-in-depth)
        if rel_posix == ".git" or rel_posix.startswith(".git/"):
            continue

        if spec.match_file(rel_posix):
            out.append(p)

    # Deterministic order
    out.sort(key=lambda p: p.relative_to(ctx.root).as_posix())
    return out


def select_files_and_important(ctx: SelectionContext) -> tuple[list[Path], list[Path]]:
    """
    Main selection pipeline. Produces the final list of files that should appear
    in the FILE LIST section, plus the resolved important files list.
    """
    all_files = discover_all_files(ctx)

    # Resolve important against the full file set so important can override exclusions.
    important = resolve_important_files(ctx, all_files)

    # Apply unified ignore semantics to the directory listing.
    selected = filter_ignored_files(ctx, all_files)

    # Merge important back in (important overrides exclusions except .git which is blocked earlier).
    selected = merge_important_files(ctx, selected, important)

    return selected, important


def is_inside_root(root: Path, p: Path) -> bool:
    root_resolved = root.resolve()
    try:
        return p.resolve().is_relative_to(root_resolved)
    except Exception:
        return False
