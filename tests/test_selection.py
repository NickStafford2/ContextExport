# tests/test_selection.py

from __future__ import annotations

import os
from pathlib import Path

from context_export.config import Config
from context_export.selection import (
    SelectionContext,
    discover_all_files,
    merge_important_files,
    resolve_important_files,
    select_files_and_important,
)


def _write(p: Path, text: str = "x") -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_discover_all_files_skips_completely_ignored_paths(tmp_path: Path) -> None:
    _write(tmp_path / "a.txt")
    _write(tmp_path / "dir" / "b.txt")
    _write(tmp_path / ".git" / "config")  # now completely ignored during discovery

    ctx = SelectionContext(root=tmp_path, config=Config())
    files = discover_all_files(ctx)

    rel = sorted(p.relative_to(tmp_path).as_posix() for p in files)
    assert rel == ["a.txt", "dir/b.txt"]


def test_resolve_important_files_only_returns_existing_files(tmp_path: Path) -> None:
    _write(tmp_path / "README.md", "hello")

    cfg = Config(important_files=("README.md", "missing.md"))
    ctx = SelectionContext(root=tmp_path, config=cfg)

    all_files = discover_all_files(ctx)
    resolved = resolve_important_files(ctx, all_files)

    rel = [p.relative_to(tmp_path).as_posix() for p in resolved]
    assert rel == ["README.md"]


def test_merge_important_files_deduplicates_and_sorts_by_relative_path(
    tmp_path: Path,
) -> None:
    a = tmp_path / "a.txt"
    b = tmp_path / "dir" / "b.txt"
    _write(a)
    _write(b)

    ctx = SelectionContext(root=tmp_path, config=Config())

    selected = [b, a, a]
    important = [a]

    merged = merge_important_files(ctx, selected, important)
    rel = [p.relative_to(tmp_path).as_posix() for p in merged]

    assert rel == ["a.txt", "dir/b.txt"]


def test_select_files_excludes_by_patterns_but_keeps_important_files_when_not_completely_ignored(
    tmp_path: Path,
) -> None:
    _write(tmp_path / "docs" / "note.txt", "important content")
    _write(tmp_path / "keep.txt", "keep")

    cfg = Config(
        completely_ignore=(".git/", ".git"),
        exclude_from_dir_list=("docs/",),
        important_files=("docs/note.txt",),
        respect_gitignore=False,
    )
    ctx = SelectionContext(root=tmp_path, config=cfg)

    selected_files, important_files = select_files_and_important(ctx)
    rel_selected = [p.relative_to(tmp_path).as_posix() for p in selected_files]
    rel_important = [p.relative_to(tmp_path).as_posix() for p in important_files]

    assert "keep.txt" in rel_selected
    assert "docs/note.txt" in rel_selected
    assert rel_important == ["docs/note.txt"]


def test_select_files_completely_ignore_trumps_important_files(tmp_path: Path) -> None:
    _write(tmp_path / ".venv" / "note.txt", "important content")
    _write(tmp_path / "keep.txt", "keep")

    cfg = Config(
        important_files=(".venv/note.txt",),
        respect_gitignore=False,
    )
    ctx = SelectionContext(root=tmp_path, config=cfg)

    selected_files, important_files = select_files_and_important(ctx)
    rel_selected = [p.relative_to(tmp_path).as_posix() for p in selected_files]
    rel_important = [p.relative_to(tmp_path).as_posix() for p in important_files]

    assert "keep.txt" in rel_selected
    assert ".venv/note.txt" not in rel_selected
    assert ".venv/note.txt" not in rel_important


def test_select_files_respects_gitignore_patterns_when_enabled(tmp_path: Path) -> None:
    _write(tmp_path / "a.txt")
    _write(tmp_path / "ignored.log")

    ctx = SelectionContext(
        root=tmp_path,
        config=Config(),
        respect_gitignore=True,
        gitignore_patterns=("*.log",),
    )

    selected_files, important_files = select_files_and_important(ctx)
    rel_selected = [p.relative_to(tmp_path).as_posix() for p in selected_files]
    rel_important = [p.relative_to(tmp_path).as_posix() for p in important_files]

    assert rel_selected == ["a.txt"]
    assert rel_important == []


def test_discover_all_files_skips_symlink_dirs_and_records_them(tmp_path: Path) -> None:
    target = tmp_path / "real_dir"
    target.mkdir()
    _write(target / "inside.txt")

    link = tmp_path / "linked_dir"
    try:
        os.symlink(target, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        return

    ctx = SelectionContext(root=tmp_path, config=Config(), follow_symlink_dirs=False)
    files = discover_all_files(ctx)

    rel = [p.relative_to(tmp_path).as_posix() for p in files]
    assert "real_dir/inside.txt" in rel
    assert "linked_dir/inside.txt" not in rel
    assert len(ctx.skipped_symlink_dirs) == 1
    assert ctx.skipped_symlink_dirs[0][0] == link


def test_discover_all_files_can_follow_symlink_dirs_when_enabled(
    tmp_path: Path,
) -> None:
    target = tmp_path / "real_dir"
    target.mkdir()
    _write(target / "inside.txt")

    link = tmp_path / "linked_dir"
    try:
        os.symlink(target, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        return

    ctx = SelectionContext(root=tmp_path, config=Config(), follow_symlink_dirs=True)
    files = discover_all_files(ctx)

    rel = sorted(p.relative_to(tmp_path).as_posix() for p in files)
    assert "real_dir/inside.txt" in rel
    assert "linked_dir/inside.txt" in rel
