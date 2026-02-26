from dataclasses import dataclass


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
