# tests/test_core.py

from __future__ import annotations

import os
from pathlib import Path

from context_export.config import Config, load_config
from context_export.core import run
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


def test_load_config_missing_file_returns_defaults_and_no_stdout(
    tmp_path: Path, capsys
):
    cfg = load_config(tmp_path)  # no context-export.toml exists
    out = capsys.readouterr()
    assert out.out == ""  # should not pollute stdout
    assert isinstance(cfg, Config)
    assert ".git" in cfg.exclude_from_dir_list
    assert cfg.important_files == ()


def test_discover_all_files_finds_all_files(tmp_path: Path):
    _write(tmp_path / "a.txt")
    _write(tmp_path / "dir" / "b.txt")
    _write(tmp_path / ".git" / "config")  # discover does not filter

    ctx = SelectionContext(root=tmp_path, config=Config())
    files = discover_all_files(ctx)

    rel = sorted(str(p.relative_to(tmp_path).as_posix()) for p in files)
    assert rel == [".git/config", "a.txt", "dir/b.txt"]


def test_resolve_important_files_only_returns_existing_files(tmp_path: Path):
    _write(tmp_path / "README.md", "hello")
    cfg = Config(important_files=("README.md", "missing.md"))
    ctx = SelectionContext(root=tmp_path, config=cfg)

    # resolve_important_files matches against discovered files
    all_files = discover_all_files(ctx)
    resolved = resolve_important_files(ctx, all_files)

    rel = [str(p.relative_to(tmp_path).as_posix()) for p in resolved]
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
    rel = [str(p.relative_to(tmp_path).as_posix()) for p in merged]

    # Sorted and deduped
    assert rel == ["a.txt", "dir/b.txt"]


def test_select_files_excludes_by_patterns_but_keeps_important_files_even_if_ignored(
    tmp_path: Path,
):
    _write(tmp_path / ".venv" / "note.txt", "important content")
    _write(tmp_path / "keep.txt", "keep")

    cfg = Config(
        exclude_from_dir_list=(".venv/",),
        important_files=(".venv/note.txt",),
    )
    ctx = SelectionContext(root=tmp_path, config=cfg)

    selected_files, _important_files = select_files_and_important(ctx)
    rel = [str(p.relative_to(tmp_path).as_posix()) for p in selected_files]

    assert "keep.txt" in rel
    assert ".venv/note.txt" in rel


def test_run_output_structure_and_includes_important_contents(tmp_path: Path):
    _write(tmp_path / "README.md", "readme here")
    _write(tmp_path / "src" / "x.py", "print('hi')")

    # config that marks README as important
    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list= [".git", ".venv", "__pycache__", ".pytest_cache"]
important_files = ["README.md"]
""".lstrip(),
    )

    text = run(str(tmp_path))

    assert "=== PROJECT ROOT ===" in text
    assert "=== FILE LIST (RELATIVE TO PROJECT ROOT) ===" in text
    assert "=== IMPORTANT FILES (FROM CONFIG) ===" in text
    assert "=== IMPORTANT FILE CONTENTS ===" in text

    # File list includes files (toml + readme + src file)
    assert "README.md" in text
    assert "context-export.toml" in text
    assert "src/x.py" in text

    # Important section lists README.md
    assert "\nREADME.md\n" in text

    # Contents section includes README contents under header
    assert "--- README.md ---" in text
    assert "readme here" in text


def test_run_skips_excluded_dirs_in_file_list(tmp_path: Path):
    _write(tmp_path / ".venv" / "ignored.txt", "nope")
    _write(tmp_path / "keep.txt", "yep")

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list = [".venv"]
important_files = []
""".lstrip(),
    )

    text = run(str(tmp_path))

    # keep.txt should appear, .venv/ignored.txt should not
    assert "keep.txt" in text
    assert ".venv/ignored.txt" not in text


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
        )
    )
    ctx = SelectionContext(root=tmp_path, config=cfg)

    selected_files, _important_files = select_files_and_important(ctx)
    rel = sorted(str(p.relative_to(tmp_path).as_posix()) for p in selected_files)

    assert rel == ["keep.txt", "nested/also_keep.txt"]


def test_git_is_always_excluded_even_if_marked_important(tmp_path: Path):
    _write(tmp_path / ".git" / "config", "nope")

    cfg = Config(
        exclude_from_dir_list=(),
        important_files=(".git/config",),
    )
    ctx = SelectionContext(root=tmp_path, config=cfg)

    selected_files, _important_files = select_files_and_important(ctx)
    rel = [str(p.relative_to(tmp_path).as_posix()) for p in selected_files]

    assert ".git/config" not in rel


def test_symlink_dir_is_not_traversed_and_is_reported(tmp_path: Path):
    # real dir with a file
    real = tmp_path / "real"
    _write(real / "inside.txt", "x")

    # symlinked dir
    link = tmp_path / "linkdir"
    os.symlink(real, link)

    cfg = Config(exclude_from_dir_list=(), important_files=())
    ctx = SelectionContext(root=tmp_path, config=cfg)
    ctx.skipped_symlink_dirs = []
    ctx.follow_symlink_dirs = False
    ctx.include_symlink_files = True

    files = discover_all_files(ctx)
    rel = sorted(str(p.relative_to(tmp_path).as_posix()) for p in files)

    # should include real/inside.txt
    assert "real/inside.txt" in rel

    # should NOT traverse linkdir/inside.txt
    assert "linkdir/inside.txt" not in rel

    # should record the skipped dir
    skipped = [
        str(p.relative_to(tmp_path).as_posix()) for p, _ in ctx.skipped_symlink_dirs
    ]
    assert "linkdir" in skipped
