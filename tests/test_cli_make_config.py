from pathlib import Path
import pytest

from context_export.config import write_sample_config, sample_config_text


def test_write_sample_config_creates_file(tmp_path: Path):
    p = write_sample_config(tmp_path)
    assert p.exists()
    assert p.name == "context-export.toml"
    assert p.read_text(encoding="utf-8") == sample_config_text()


def test_write_sample_config_does_not_overwrite(tmp_path: Path):
    (tmp_path / "context-export.toml").write_text("nope", encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_sample_config(tmp_path)
