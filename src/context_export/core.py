from __future__ import annotations


def run(project_root: str | None = None) -> str:
    root = project_root or "."
    return f"hello from context-export (project_root={root})"
