from __future__ import annotations

from pathlib import Path
from .config import load_config
from .selection import (
    SelectionContext,
    select_files_and_important,
)
from .gitignore import load_root_gitignore_patterns
from .render import render_context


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
