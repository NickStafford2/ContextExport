# tests/test_core.py

from __future__ import annotations

import os
from pathlib import Path

from context_export.core import run


def _write(p: Path, text: str = "x") -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_run_output_structure_and_includes_important_contents(tmp_path: Path):
    _write(tmp_path / "README.md", "readme here")
    _write(tmp_path / "src" / "x.py", "print('hi')")

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list= [".venv", "__pycache__", ".pytest_cache"]
important_files = ["README.md"]
respect_gitignore = true
""".lstrip(),
    )

    text = run(str(tmp_path))

    # structure
    assert "=== PROJECT ROOT ===" in text
    assert "=== FILE LIST (RELATIVE TO PROJECT ROOT) ===" in text
    assert "=== IMPORTANT FILES (FROM CONFIG) ===" in text
    assert "=== IMPORTANT FILE CONTENTS ===" in text

    # file list contains discovered files
    assert "README.md" in text
    assert "context-export.toml" in text
    assert "src/x.py" in text

    # important section lists README.md
    assert "\nREADME.md\n" in text

    # contents section includes README contents under header
    assert "--- README.md ---" in text
    assert "readme here" in text


def test_run_respects_exclude_from_dir_list(tmp_path: Path):
    _write(tmp_path / ".venv" / "ignored.txt", "nope")
    _write(tmp_path / "keep.txt", "yep")

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list = [".venv/"]
important_files = []
respect_gitignore = false
""".lstrip(),
    )

    text = run(str(tmp_path))

    assert "keep.txt" in text
    assert ".venv/ignored.txt" not in text


def test_run_important_files_override_exclusions_except_git(tmp_path: Path):
    _write(tmp_path / ".venv" / "note.txt", "important content")
    _write(tmp_path / "keep.txt", "keep")

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list = [".venv/"]
important_files = [".venv/note.txt"]
respect_gitignore = false
""".lstrip(),
    )

    text = run(str(tmp_path))

    # file list includes both keep and the important file under excluded dir
    assert "keep.txt" in text
    assert ".venv/note.txt" in text

    # important contents are included
    assert "--- .venv/note.txt ---" in text
    assert "important content" in text


def test_run_git_is_never_included_even_if_marked_important(tmp_path: Path):
    _write(tmp_path / ".git" / "config", "nope")
    _write(tmp_path / "keep.txt", "yep")

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list = []
important_files = [".git/config"]
respect_gitignore = false
""".lstrip(),
    )

    text = run(str(tmp_path))

    assert "keep.txt" in text
    assert ".git/config" not in text
    assert "--- .git/config ---" not in text
    assert "nope" not in text


def test_run_respects_root_gitignore_when_enabled(tmp_path: Path):
    _write(tmp_path / "ignore_me.txt", "no")
    _write(tmp_path / "keep.txt", "yes")

    _write(
        tmp_path / ".gitignore",
        """
ignore_me.txt
""".lstrip(),
    )

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list = []
important_files = []
respect_gitignore = true
""".lstrip(),
    )

    text = run(str(tmp_path))

    assert "keep.txt" in text
    assert "ignore_me.txt" not in text


def test_run_does_not_use_gitignore_when_disabled(tmp_path: Path):
    _write(tmp_path / "ignore_me.txt", "no")
    _write(tmp_path / "keep.txt", "yes")

    _write(
        tmp_path / ".gitignore",
        """
ignore_me.txt
""".lstrip(),
    )

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list = []
important_files = []
respect_gitignore = false
""".lstrip(),
    )

    text = run(str(tmp_path))

    assert "keep.txt" in text
    assert "ignore_me.txt" in text


def test_run_reports_skipped_symlink_directories(tmp_path: Path):
    real = tmp_path / "real"
    _write(real / "inside.txt", "x")

    link = tmp_path / "linkdir"
    os.symlink(real, link)

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list = []
important_files = []
respect_gitignore = false
""".lstrip(),
    )

    text = run(str(tmp_path))

    # should list the real file
    assert "real/inside.txt" in text

    # should not traverse into the symlink dir
    assert "linkdir/inside.txt" not in text

    # should report skipped symlink dirs section + entry
    assert "=== SKIPPED SYMLINK DIRECTORIES ===" in text
    assert "\nlinkdir ->" in text
