from pathlib import Path


def load_root_gitignore_patterns(root: Path) -> tuple[str, ...]:
    gitignore = root / ".gitignore"
    if not gitignore.exists() or not gitignore.is_file():
        return ()
    try:
        lines = gitignore.read_text(encoding="utf-8").splitlines()
    except Exception:
        return ()
    return tuple(lines)
