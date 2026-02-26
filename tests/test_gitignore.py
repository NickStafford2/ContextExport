# tests/test_gitignore.py

from __future__ import annotations

from pathlib import Path

from context_export.gitignore import load_root_gitignore_patterns


def _write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_load_root_gitignore_patterns_missing_returns_empty(tmp_path: Path):
    assert load_root_gitignore_patterns(tmp_path) == ()


def test_load_root_gitignore_patterns_reads_lines_in_order(tmp_path: Path):
    _write(
        tmp_path / ".gitignore",
        "\n".join(
            [
                "# comment",
                "",
                ".venv/",
                "*.pyc",
                "!keep.pyc",
            ]
        )
        + "\n",
    )

    patterns = load_root_gitignore_patterns(tmp_path)
    assert patterns == ("# comment", "", ".venv/", "*.pyc", "!keep.pyc")


def test_load_root_gitignore_patterns_when_path_is_directory_returns_empty(
    tmp_path: Path,
):
    (tmp_path / ".gitignore").mkdir()
    assert load_root_gitignore_patterns(tmp_path) == ()


def test_load_root_gitignore_patterns_unreadable_returns_empty(tmp_path: Path):
    p = tmp_path / ".gitignore"
    _write(p, ".venv/\n")

    # make unreadable
    p.chmod(0)
    try:
        assert load_root_gitignore_patterns(tmp_path) == ()
    finally:
        # restore so pytest can clean up
        p.chmod(0o644)
