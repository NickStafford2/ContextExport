# tests/test_render.py

from pathlib import Path

from context_export.render import render_context


def _write(p: Path, text: str = "x") -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_render_contains_all_required_sections(tmp_path: Path):
    _write(tmp_path / "a.txt", "hello")

    text = render_context(
        root=tmp_path,
        selected_files=[tmp_path / "a.txt"],
        important_files=[tmp_path / "a.txt"],
        skipped_symlink_dirs=[],
    )

    assert "=== PROJECT ROOT ===" in text
    assert "=== FILE LIST (RELATIVE TO PROJECT ROOT) ===" in text
    assert "=== IMPORTANT FILES (FROM CONFIG) ===" in text
    assert "=== IMPORTANT FILE CONTENTS ===" in text


def test_render_uses_relative_paths(tmp_path: Path):
    _write(tmp_path / "src" / "x.py", "print('hi')")

    text = render_context(
        root=tmp_path,
        selected_files=[tmp_path / "src" / "x.py"],
        important_files=[],
        skipped_symlink_dirs=[],
    )

    assert "src/x.py" in text
    assert str(tmp_path) in text  # root appears once in PROJECT ROOT section
    assert str(tmp_path / "src" / "x.py") not in text


def test_render_prints_important_file_contents(tmp_path: Path):
    _write(tmp_path / "README.md", "readme contents")

    text = render_context(
        root=tmp_path,
        selected_files=[tmp_path / "README.md"],
        important_files=[tmp_path / "README.md"],
        skipped_symlink_dirs=[],
    )

    assert "--- README.md ---" in text
    assert "readme contents" in text


def test_render_handles_unreadable_file(tmp_path: Path):
    p = tmp_path / "bad.txt"
    _write(p, "x")

    # simulate unreadable file
    p.chmod(0)

    try:
        text = render_context(
            root=tmp_path,
            selected_files=[p],
            important_files=[p],
            skipped_symlink_dirs=[],
        )
    finally:
        p.chmod(0o644)  # restore so pytest can clean up

    assert "[ERROR READING FILE:" in text
