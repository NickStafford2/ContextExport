from pathlib import Path
from context_export.core import run


def test_respects_config_exclude_dirs(tmp_path: Path):
    (tmp_path / "keep.txt").write_text("x")
    (tmp_path / "skipdir").mkdir()
    (tmp_path / "skipdir" / "nope.txt").write_text("y")

    (tmp_path / "context-export.toml").write_text(
        "[context_export]\nexclude_dirs = ['skipdir']\n",
        encoding="utf-8",
    )

    out = run(str(tmp_path))
    assert "keep.txt" in out
    assert "skipdir/nope.txt" not in out
