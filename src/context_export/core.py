from __future__ import annotations

from pathlib import Path
import tomllib
from .config import Config
from .selection import (
    SelectionContext,
    select_files_and_important,
    resolve_important_files,
)
from .render import render_context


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


def load_root_gitignore_patterns(root: Path) -> tuple[str, ...]:
    gitignore = root / ".gitignore"
    if not gitignore.exists() or not gitignore.is_file():
        return ()
    try:
        lines = gitignore.read_text(encoding="utf-8").splitlines()
    except Exception:
        return ()
    return tuple(lines)


def run(project_root: str | None = None) -> str:
    root = Path(project_root or ".").resolve()
    cfg = load_config(root)
    gitignore_patterns = (
        load_root_gitignore_patterns(root) if cfg.respect_gitignore else ()
    )
    ctx = SelectionContext(
        root=root,
        config=cfg,
        respect_gitignore=cfg.respect_gitignore,
        gitignore_patterns=gitignore_patterns,
    )

    (selected_files, important_file_paths) = select_files_and_important(ctx)

    return render_context(
        root=root,
        selected_files=selected_files,
        important_files=important_file_paths,
        skipped_symlink_dirs=ctx.skipped_symlink_dirs,
    )
