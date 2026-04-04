from __future__ import annotations

from pathlib import Path

from context_export.core import run


def _write(path: Path, content: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_run_prints_selected_files_and_important_file_contents(tmp_path: Path) -> None:
    _write(tmp_path / "README.md", "# Hello\n")
    _write(tmp_path / "src" / "app.py", "print('hi')\n")
    _write(tmp_path / "notes.txt", "do not print me\n")

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list = []
important_files = ["README.md", "src/**/*.py"]
respect_gitignore = false
""".lstrip(),
    )

    text = run(str(tmp_path))

    assert "=== PROJECT ROOT ===" in text
    assert "=== FILE LIST (RELATIVE TO PROJECT ROOT) ===" in text
    assert "README.md" in text
    assert "src/app.py" in text
    assert "notes.txt" in text

    assert "=== IMPORTANT FILES (FROM CONFIG) ===" in text
    assert "--- README.md ---" in text
    assert "--- src/app.py ---" in text
    assert "# Hello" in text
    assert "print('hi')" in text

    assert "--- notes.txt ---" not in text
    assert "do not print me" not in text


def test_run_important_files_override_exclude_from_dir_list(tmp_path: Path) -> None:
    _write(tmp_path / "kept.txt", "keep me\n")

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
exclude_from_dir_list = ["kept.txt"]
important_files = ["kept.txt"]
respect_gitignore = false
""".lstrip(),
    )

    text = run(str(tmp_path))

    assert "kept.txt" in text
    assert "--- kept.txt ---" in text
    assert "keep me" in text


def test_run_completely_ignore_trumps_important_files(tmp_path: Path) -> None:
    _write(tmp_path / "secret" / "keep_out.txt", "nope\n")
    _write(tmp_path / "visible.txt", "yep\n")

    _write(
        tmp_path / "context-export.toml",
        """
[context_export]
completely_ignore = ["secret/"]
exclude_from_dir_list = []
important_files = ["secret/keep_out.txt"]
respect_gitignore = false
""".lstrip(),
    )

    text = run(str(tmp_path))

    assert "visible.txt" in text
    assert "secret/keep_out.txt" not in text
    assert "--- secret/keep_out.txt ---" not in text
    assert "nope" not in text


def test_run_respects_root_gitignore_when_enabled(tmp_path: Path) -> None:
    _write(tmp_path / ".gitignore", "ignored.txt\n")
    _write(tmp_path / "ignored.txt", "hidden\n")
    _write(tmp_path / "shown.txt", "visible\n")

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

    assert "shown.txt" in text
    assert "ignored.txt" not in text


def test_run_does_not_respect_root_gitignore_when_disabled(tmp_path: Path) -> None:
    _write(tmp_path / ".gitignore", "ignored.txt\n")
    _write(tmp_path / "ignored.txt", "hidden\n")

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

    assert "ignored.txt" in text


def test_run_git_directory_is_never_included(tmp_path: Path) -> None:
    _write(tmp_path / ".git" / "config", "[core]\n")
    _write(tmp_path / "normal.txt", "ok\n")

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

    assert "normal.txt" in text
    assert ".git/config" not in text
    assert "--- .git/config ---" not in text
