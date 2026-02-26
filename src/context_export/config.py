from dataclasses import dataclass

from pathlib import Path
import tomllib


@dataclass(frozen=True)
class Config:
    exclude_from_dir_list: tuple[str, ...] = (
        ".git/",  # Note that this is hard excluded anyway. Just being clear
        ".venv/",
        "__pycache__/",
        ".pytest_cache/",
    )
    important_files: tuple[str, ...] = ()
    respect_gitignore: bool = True


def load_config(project_root: Path, filename: str = "context-export.toml") -> Config:
    """
    Load config from a TOML file in the project root.
    If it doesn't exist, return defaults.
    """
    cfg_path = project_root / filename
    if not cfg_path.exists():
        # IMPORTANT: don't print to stdout in library code; run() decides output.
        # You can add a verbose flag later to emit this to stderr.
        return Config()

    data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
    section = data.get("context_export", {})
    exclude_from_dir_list = tuple(
        section.get("exclude_from_dir_list", Config.exclude_from_dir_list)
    )
    important_files = tuple(section.get("important_files", []))
    respect_gitignore = section.get("respect_gitignore", True)

    return Config(
        exclude_from_dir_list=exclude_from_dir_list,
        important_files=important_files,
        respect_gitignore=respect_gitignore,
    )
