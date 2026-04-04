from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import pathspec

from .config import Config
from .ignore import IgnoreMatcher, to_rel_posix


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


def build_completely_ignore_matcher(ctx: SelectionContext) -> IgnoreMatcher:
    """
    Build the strongest ignore layer.

    Files/directories matching these patterns are never searched, never selected,
    never considered for important_files, and cannot be brought back later.
    """
    return IgnoreMatcher.from_patterns(ctx.config.completely_ignore)


def discover_all_files(ctx: SelectionContext) -> list[Path]:
    """
    Discover all files under the project root.

    Policy:
    - Never descend into paths matched by completely_ignore.
    - Never include files matched by completely_ignore.
    - Never descend into symlinked directories unless follow_symlink_dirs=True.
    - Optionally include symlinked files (include_symlink_files=True).
    - Record skipped symlink dirs in ctx.skipped_symlink_dirs.
    """
    import os

    root = ctx.root
    files: list[Path] = []

    root_resolved = root.resolve()
    completely_ignore = build_completely_ignore_matcher(ctx)

    def is_inside_root_resolved(p: Path) -> bool:
        try:
            return p.resolve().is_relative_to(root_resolved)
        except Exception:
            return False

    def is_completely_ignored(p: Path) -> bool:
        rel_posix = to_rel_posix(root, p)
        return completely_ignore.is_ignored(rel_posix)

    def walk_dir(d: Path) -> None:
        try:
            with os.scandir(d) as it:
                for entry in it:
                    try:
                        name = entry.name
                    except Exception:
                        continue

                    p = d / name

                    # Hard ignore first: do not search or consider these at all.
                    try:
                        if is_completely_ignored(p):
                            continue
                    except Exception:
                        continue

                    # Symlink handling first
                    if entry.is_symlink():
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

                            walk_dir(p)
                            continue

                    if entry.is_dir(follow_symlinks=False):
                        walk_dir(p)
                        continue

                    if entry.is_file(follow_symlinks=False):
                        if entry.is_symlink():
                            if not ctx.include_symlink_files:
                                continue
                            if not is_inside_root_resolved(p):
                                continue

                        files.append(p)
                        continue

        except PermissionError:
            return
        except FileNotFoundError:
            return

    walk_dir(root)
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


def build_exclude_matcher(ctx: SelectionContext) -> IgnoreMatcher:
    """
    Build the unified ignore matcher for directory listing exclusions.

    Semantics:
    - Apply config.exclude_from_dir_list as gitignore-style patterns.
    - Optionally apply discovered gitignore patterns if respect_gitignore is enabled.
    - completely_ignore is NOT handled here; it is enforced earlier during discovery.
    """
    patterns: list[str] = []

    patterns.extend(ctx.config.exclude_from_dir_list)

    if ctx.respect_gitignore:
        patterns.extend(ctx.gitignore_patterns)

    return IgnoreMatcher.from_patterns(patterns)


def filter_ignored_files(ctx: SelectionContext, paths: Iterable[Path]) -> list[Path]:
    """
    Remove files ignored by the normal directory-list matcher
    (config excludes + optional gitignore excludes),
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
    deterministic order.
    """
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
    inside the project root.

    Important files may override normal exclusions, but may NOT override completely_ignore.
    """
    root_resolved = ctx.root.resolve()
    completely_ignore = build_completely_ignore_matcher(ctx)

    patterns = []
    for pat in ctx.config.important_files:
        pat_str = str(pat).replace("\\", "/").lstrip("./")
        if not pat_str:
            continue
        patterns.append(pat_str)

    if not patterns:
        return []

    spec = pathspec.PathSpec.from_lines("gitwildmatch", patterns)

    out: list[Path] = []
    for p in all_files:
        try:
            if not p.resolve().is_relative_to(root_resolved):
                continue
        except Exception:
            continue

        rel_posix = to_rel_posix(ctx.root, p)

        if completely_ignore.is_ignored(rel_posix):
            continue

        if spec.match_file(rel_posix):
            out.append(p)

    out.sort(key=lambda p: p.relative_to(ctx.root).as_posix())
    return out


def select_files_and_important(ctx: SelectionContext) -> tuple[list[Path], list[Path]]:
    """
    Main selection pipeline. Produces the final list of files that should appear
    in the FILE LIST section, plus the resolved important files list.

    Precedence:
    1. completely_ignore
    2. normal excludes / root .gitignore
    3. important_files may restore files excluded by normal excludes
    """
    all_files = discover_all_files(ctx)

    important = resolve_important_files(ctx, all_files)
    selected = filter_ignored_files(ctx, all_files)
    selected = merge_important_files(ctx, selected, important)

    return selected, important


def is_inside_root(root: Path, p: Path) -> bool:
    root_resolved = root.resolve()
    try:
        return p.resolve().is_relative_to(root_resolved)
    except Exception:
        return False
