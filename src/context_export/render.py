from __future__ import annotations

from pathlib import Path
from typing import Iterable


def render_context(
    root: Path,
    selected_files: Iterable[Path],
    important_files: Iterable[Path],
    skipped_symlink_dirs: Iterable[tuple[Path, str | None]],
) -> str:
    lines: list[str] = []

    lines.append("=== PROJECT ROOT ===")
    lines.append(str(root))
    lines.append("")
    lines.append("=== FILE LIST (RELATIVE TO PROJECT ROOT) ===")
    lines.append("")

    for path in selected_files:
        lines.append(path.relative_to(root).as_posix())

    skipped_symlink_dirs = list(skipped_symlink_dirs)
    if skipped_symlink_dirs:
        lines.append("")
        lines.append("=== SKIPPED SYMLINK DIRECTORIES ===")
        lines.append("")
        for p, target in skipped_symlink_dirs:
            rel = p.relative_to(root).as_posix()
            if target:
                lines.append(f"{rel} -> {target}")
            else:
                lines.append(f"{rel} -> [unresolved]")

    important_files = list(important_files)

    lines.append("")
    lines.append("=== IMPORTANT FILES (FROM CONFIG) ===")
    lines.append("")
    for path in important_files:
        lines.append(path.relative_to(root).as_posix())

    lines.append("")
    lines.append("=== IMPORTANT FILE CONTENTS ===")
    lines.append("")

    for path in important_files:
        rel = path.relative_to(root).as_posix()

        lines.append(f"--- {rel} ---")
        lines.append("")

        try:
            content = path.read_text(encoding="utf-8")
        except Exception as e:
            content = f"[ERROR READING FILE: {e}]"

        lines.append(content)
        lines.append("")

    return "\n".join(lines)
