from dataclasses import dataclass

from pathlib import Path
import tomllib


@dataclass(frozen=True)
class Config:
    exclude_from_dir_list: tuple[str, ...] = (
        # hard rule still enforced elsewhere, but keep it here for clarity
        ".git/",
        ".git",
        # python
        ".venv/",
        "venv/",
        "__pycache__/",
        "*.pyc",
        "*.pyo",
        "*.pyd",
        ".pytest_cache/",
        ".mypy_cache/",
        ".ruff_cache/",
        ".tox/",
        ".nox/",
        ".coverage",
        "coverage/",
        "htmlcov/",
        ".hypothesis/",
        ".python-version",
        # packaging / build outputs
        "build/",
        "dist/",
        "*.egg-info/",
        ".eggs/",
        # node / frontend
        "node_modules/",
        ".npm/",
        ".pnpm-store/",
        ".yarn/",
        ".yarnrc",
        ".yarnrc.yml",
        ".pnp.*",
        ".next/",
        ".nuxt/",
        ".svelte-kit/",
        "out/",
        ".parcel-cache/",
        ".turbo/",
        ".vite/",
        ".cache/",
        "storybook-static/",
        # rust / go / java / dotnet (common build dirs)
        "target/",
        "vendor/",
        "bin/",
        "obj/",
        "*.class",
        "*.jar",
        "*.war",
        # mac/windows cruft
        ".DS_Store",
        "Thumbs.db",
        "Desktop.ini",
        # editors / IDEs
        ".idea/",
        ".vscode/",
        "*.swp",
        "*.swo",
        # logs and temp
        "*.log",
        "*.tmp",
        "*.temp",
        # secrets / credentials (common filenames)
        ".env",
        ".env.*",
        "*.pem",
        "*.key",
        "*.p12",
        "*.pfx",
        "id_rsa",
        "id_ed25519",
        "*_rsa",
        "*_ed25519",
        # terraform / infra state
        ".terraform/",
        "*.tfstate",
        "*.tfstate.*",
        # large data / db files (usually not useful for “context”)
        "*.sqlite",
        "*.sqlite3",
        "*.db",
        "*.mdb",
        # archives / binaries (usually junk for LLM context)
        "*.zip",
        "*.tar",
        "*.tar.gz",
        "*.tgz",
        "*.7z",
        "*.rar",
        "*.gz",
        "*.bz2",
        "*.xz",
        "*.exe",
        "*.dll",
        "*.so",
        "*.dylib",
        "*.bin",
        "*.obj",
        "*.o",
        "*.a",
        "*.lib",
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
