from __future__ import annotations

from pathlib import Path


def run(project_root: str | None = None) -> str:
    """
    Walk the project root and list all files.
    Returns a formatted string.
    """
    root = Path(project_root or ".").resolve()

    lines: list[str] = []

    lines.append("=== PROJECT ROOT ===")
    lines.append(str(root))
    lines.append("")
    lines.append("=== FILE LIST (RELATIVE TO PROJECT ROOT) ===")
    lines.append("")

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue

        # Skip common unwanted directories
        if ".git" in path.parts:
            continue
        if ".venv" in path.parts:
            continue

        rel = path.relative_to(root)
        lines.append(str(rel))

    return "\n".join(lines)
