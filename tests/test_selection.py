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


def test_discover_all_files_finds_all_files(tmp_path: Path):
    _write(tmp_path / "a.txt")
    _write(tmp_path / "dir" / "b.txt")
    _write(tmp_path / ".git" / "config")  # discover does not filter

    ctx = SelectionContext(root=tmp_path, config=Config())
    files = discover_all_files(ctx)

    rel = sorted(p.relative_to(tmp_path).as_posix() for p in files)
    assert rel == [".git/config", "a.txt", "dir/b.txt"]


def test_resolve_important_files_only_returns_existing_files(tmp_path: Path):
    _write(tmp_path / "README.md", "hello")

    cfg = Config(important_files=("README.md", "missing.md"))
    ctx = SelectionContext(root=tmp_path, config=cfg)

    all_files = discover_all_files(ctx)
    resolved = resolve_important_files(ctx, all_files)

    rel = [p.relative_to(tmp_path).as_posix() for p in resolved]
    assert rel == ["README.md"]


def test_merge_important_files_deduplicates_and_sorts_by_relative_path(tmp_path: Path):
    a = tmp_path / "a.txt"
    b = tmp_path / "dir" / "b.txt"
    _write(a)
    _write(b)

    ctx = SelectionContext(root=tmp_path, config=Config())

    # Deliberately unsorted input and duplicate paths
    selected = [b, a, a]
    important = [a]

    merged = merge_important_files(ctx, selected, important)
    rel = [p.relative_to(tmp_path).as_posix() for p in merged]

    assert rel == ["a.txt", "dir/b.txt"]


def test_select_files_excludes_by_patterns_but_keeps_important_files_even_if_ignored(
    tmp_path: Path,
):
    _write(tmp_path / ".venv" / "note.txt", "important content")
    _write(tmp_path / "keep.txt", "keep")

    cfg = Config(
        exclude_from_dir_list=(".venv/",),
        important_files=(".venv/note.txt",),
        respect_gitignore=False,
    )
    ctx = SelectionContext(root=tmp_path, config=cfg)

    selected_files, important_files = select_files_and_important(ctx)
    rel_selected = [p.relative_to(tmp_path).as_posix() for p in selected_files]
    rel_important = [p.relative_to(tmp_path).as_posix() for p in important_files]

    assert "keep.txt" in rel_selected
    assert ".venv/note.txt" in rel_selected
    assert rel_important == [".venv/note.txt"]


def test_config_exclude_from_dir_list_uses_gitignore_semantics(tmp_path: Path):
    _write(tmp_path / "keep.txt")
    _write(tmp_path / ".venv" / "pyvenv.cfg")
    _write(tmp_path / "__pycache__" / "x.pyc")
    _write(tmp_path / "nested" / ".pytest_cache" / "cache.txt")
    _write(tmp_path / "nested" / "also_keep.txt")

    cfg = Config(
        exclude_from_dir_list=(
            ".venv/",
            "__pycache__/",
            ".pytest_cache/",
        ),
        respect_gitignore=False,
    )
    ctx = SelectionContext(root=tmp_path, config=cfg)

    selected_files, _important_files = select_files_and_important(ctx)
    rel = sorted(p.relative_to(tmp_path).as_posix() for p in selected_files)

    assert rel == ["keep.txt", "nested/also_keep.txt"]


def test_git_is_always_excluded_even_if_marked_important(tmp_path: Path):
    _write(tmp_path / ".git" / "config", "nope")
    _write(tmp_path / "keep.txt", "yep")

    cfg = Config(
        exclude_from_dir_list=(),
        important_files=(".git/config",),
        respect_gitignore=False,
    )
    ctx = SelectionContext(root=tmp_path, config=cfg)

    selected_files, important_files = select_files_and_important(ctx)
    rel_selected = [p.relative_to(tmp_path).as_posix() for p in selected_files]
    rel_important = [p.relative_to(tmp_path).as_posix() for p in important_files]

    assert "keep.txt" in rel_selected
    assert ".git/config" not in rel_selected
    assert rel_important == []


def test_symlink_dir_is_not_traversed_and_is_reported(tmp_path: Path):
    # real dir with a file
    real = tmp_path / "real"
    _write(real / "inside.txt", "x")

    # symlinked dir
    link = tmp_path / "linkdir"
    os.symlink(real, link)

    cfg = Config(exclude_from_dir_list=(), important_files=(), respect_gitignore=False)
    ctx = SelectionContext(root=tmp_path, config=cfg)

    ctx.skipped_symlink_dirs = []
    ctx.follow_symlink_dirs = False
    ctx.include_symlink_files = True

    files = discover_all_files(ctx)
    rel = sorted(p.relative_to(tmp_path).as_posix() for p in files)

    assert "real/inside.txt" in rel
    assert "linkdir/inside.txt" not in rel

    skipped = [p.relative_to(tmp_path).as_posix() for p, _ in ctx.skipped_symlink_dirs]
    assert "linkdir" in skipped


def test_select_files_completely_ignore_trumps_important_files(tmp_path: Path):
    _write(tmp_path / "blocked" / "x.txt")
    _write(tmp_path / "keep.txt")

    ctx = SelectionContext(
        root=tmp_path,
        config=Config(
            completely_ignore=("blocked/",),
            exclude_from_dir_list=(),
            important_files=("blocked/x.txt",),
            respect_gitignore=False,
        ),
    )

    selected, important = select_files_and_important(ctx)

    rel_selected = [p.relative_to(tmp_path).as_posix() for p in selected]
    rel_important = [p.relative_to(tmp_path).as_posix() for p in important]

    assert "keep.txt" in rel_selected
    assert "blocked/x.txt" not in rel_selected
    assert "blocked/x.txt" not in rel_important
