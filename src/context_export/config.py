from dataclasses import dataclass
from pathlib import Path
import tomllib


@dataclass(frozen=True)
class Config:
    completely_ignore: tuple[str, ...] = (
        # hard rule: repository metadata is never searched or included
        ".git/",
        ".git",
    )

    exclude_from_dir_list: tuple[str, ...] = (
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
        return Config()

    data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
    section = data.get("context_export", {})

    completely_ignore = tuple(
        section.get("completely_ignore", Config.completely_ignore)
    )
    exclude_from_dir_list = tuple(
        section.get("exclude_from_dir_list", Config.exclude_from_dir_list)
    )
    important_files = tuple(section.get("important_files", []))
    respect_gitignore = section.get("respect_gitignore", True)

    return Config(
        completely_ignore=completely_ignore,
        exclude_from_dir_list=exclude_from_dir_list,
        important_files=important_files,
        respect_gitignore=respect_gitignore,
    )


def sample_config_text() -> str:
    """
    Return a starter config users can customize.
    Keep it small, safe, and broadly useful.
    """
    return """\
# context-export.toml
#
# Patterns use .gitignore-style matching (gitwildmatch semantics).

[context_export]
# Hard ignore layer.
# These paths are never searched, never listed, never printed,
# and cannot be re-included by important_files.
completely_ignore = [
  ".git/",
]

# Exclusions apply only to the FILE LIST.
# important_files can override these exclusions.
exclude_from_dir_list = [
  ".venv/",
  "__pycache__/",
  "dist/",
  "build/",
  "node_modules/",
]

# Files whose contents will always be included under "IMPORTANT FILE CONTENTS".
# Globs are allowed.
# IMPORTANT: important_files cannot override completely_ignore.
important_files = [
  "README.md",
  "context-export.toml",
  "src/**/*.py",
  "tests/**/*.py",
]

# If true, also apply patterns from the project's root .gitignore to the FILE LIST.
respect_gitignore = true
"""


def write_sample_config(
    project_root: Path,
    filename: str = "context-export.toml",
    *,
    overwrite: bool = False,
) -> Path:
    """
    Write a sample config into project_root. Returns the path written.

    By default, will not overwrite an existing file.
    """
    project_root = project_root.resolve()
    out_path = (project_root / filename).resolve()

    if out_path.exists() and not overwrite:
        raise FileExistsError(f"{out_path} already exists")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(sample_config_text(), encoding="utf-8", newline="\n")
    return out_path
