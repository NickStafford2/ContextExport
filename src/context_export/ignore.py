from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pathspec


@dataclass(frozen=True)
class IgnoreMatcher:
    """
    Gitignore-style matcher using pathspec.

    Patterns are expected to be .gitignore lines (may include comments, negations, etc.).
    Matching is done against *project-root-relative* POSIX paths (with forward slashes).
    """

    spec: pathspec.PathSpec

    @classmethod
    def from_patterns(cls, patterns: Iterable[str]) -> "IgnoreMatcher":
        # gitwildmatch implements the semantics most people mean by ".gitignore style"
        spec = pathspec.PathSpec.from_lines("gitwildmatch", patterns)
        return cls(spec=spec)

    def is_ignored(self, rel_path: str) -> bool:
        # rel_path must be posix, relative to root, no leading "./"
        return self.spec.match_file(rel_path)


def to_rel_posix(root: Path, p: Path) -> str:
    rel = p.relative_to(root)
    return rel.as_posix()
