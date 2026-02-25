# src/content-export/old_code_reference.py
"""
content-export (python)
A universal project context dumper for feeding LLMs.

Port of the provided bash script with the same semantics:
- Verbosity:
    0 (default): list paths only; dump contents of [important] files
    1 (-v):      dump all non-ignored files (respects .gitignore + [notImportant])
    2 (-vv):     dump all files except [notImportant]
    3 (-vvv):    dump everything except .git
- Special rules:
    - [important] paths ALWAYS included
    - .git ALWAYS excluded
    - submodules excluded unless explicitly important (and gitignore is not queried inside submodules)

Config file: .project.env
Sections:
    [important]
        src/main.cpp
    [notImportant]
        build
        *.png

Patterns match paths relative to TARGET_DIR:
- exact literal match
- directory/prefix match
- glob match only if pattern includes glob chars (* ? [)
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


DEFAULT_IGNORE_DIRS = [
    ".git",
    ".github",
    "test",
    "tests",
    "example",
    "examples",
    "node_modules",
    "build",
    "dist",
    "__pycache__",
]

DEFAULT_METADATA_IGNORE = [
    ".gitignore",
    ".gitattributes",
    ".gitmodules",
    ".editorconfig",
    ".clang-format",
]


@dataclass(frozen=True)
class Policy:
    respect_gitignore: bool
    respect_notimportant: bool
    dump_file_contents: bool
    ignore_default_metadata: bool


VERBOSITY_POLICY: Dict[int, Policy] = {
    0: Policy(True, True, False, False),
    1: Policy(
        True, True, True, False
    ),  # NOTE: matches script docs: -v respects gitignore
    2: Policy(False, False, True, True),
    3: Policy(False, False, True, True),
}


def _run_git(
    args: Sequence[str], cwd: Path, check: bool = False
) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=check,
    )


def _is_inside_work_tree(target_dir: Path) -> bool:
    try:
        cp = _run_git(
            ["rev-parse", "--is-inside-work-tree"], cwd=target_dir, check=False
        )
        return cp.returncode == 0 and cp.stdout.strip() == "true"
    except Exception:
        return False


def _git_root(target_dir: Path) -> Optional[Path]:
    cp = _run_git(["rev-parse", "--show-toplevel"], cwd=target_dir, check=False)
    if cp.returncode != 0:
        return None
    p = cp.stdout.strip()
    return Path(p) if p else None


def _git_submodules_recursive(target_dir: Path) -> List[str]:
    # returns paths relative to git root (as git prints them), e.g. "libs/foo"
    if not _is_inside_work_tree(target_dir):
        return []
    cp = _run_git(["submodule", "status", "--recursive"], cwd=target_dir, check=False)
    if cp.returncode != 0:
        return []
    paths: List[str] = []
    for line in cp.stdout.splitlines():
        # format: " 1a2b3c4d path (heads/main)" or "-1a2b... path ..."
        parts = line.strip().split()
        if len(parts) >= 2:
            paths.append(parts[1])
    return paths


def _strip_comment_and_trim(raw: str) -> str:
    # mimic bash: strip comments after '#', then trim leading/trailing whitespace
    before_hash = raw.split("#", 1)[0]
    return before_hash.strip()


def load_project_env(config_file: Path) -> Tuple[List[str], List[str]]:
    important: List[str] = []
    not_important: List[str] = []
    if not config_file.is_file():
        return important, not_important

    current = ""
    for raw in config_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = _strip_comment_and_trim(raw)
        # normalize trailing slash like bash: line="${line%/}"
        line = line[:-1] if line.endswith("/") else line
        if not line:
            continue

        if line.startswith("[") and line.endswith("]") and len(line) >= 2:
            current = line[1:-1].strip()
            continue

        if current == "important":
            important.append(line)
        elif current == "notImportant":
            not_important.append(line)

    return important, not_important


def has_glob_chars(pat: str) -> bool:
    return any(ch in pat for ch in ["*", "?", "["])


def matches_patterns(rel: str, patterns: Sequence[str]) -> bool:
    for pat in patterns:
        if not pat:
            continue

        # literal exact match
        if rel == pat:
            return True

        # prefix/directory match (treat patterns as directory names/prefixes)
        if rel.startswith(pat + "/"):
            return True

        # glob match only if user used glob characters
        if has_glob_chars(pat):
            # fnmatch uses shell-style globs; matches "/" too on POSIX.
            if fnmatch.fnmatch(rel, pat):
                return True

    return False


def is_explicitly_important(rel: str, important_patterns: Sequence[str]) -> bool:
    return matches_patterns(rel, important_patterns)


def is_in_submodule(rel: str, submodule_paths: Sequence[str]) -> bool:
    for sm in submodule_paths:
        if rel == sm or rel.startswith(sm + "/"):
            return True
    return False


@dataclass
class GitIgnoreContext:
    use_git_ignore: bool
    git_root: Optional[Path]
    repo_prefix: str
    submodule_paths: List[str]


def build_gitignore_context(
    target_dir: Path, respect_gitignore: bool
) -> GitIgnoreContext:
    sm_paths = _git_submodules_recursive(target_dir)
    if not respect_gitignore:
        return GitIgnoreContext(False, None, "", sm_paths)

    if not _is_inside_work_tree(target_dir):
        return GitIgnoreContext(False, None, "", sm_paths)

    root = _git_root(target_dir)
    if root is None:
        return GitIgnoreContext(False, None, "", sm_paths)

    # ensure target_dir is within root
    try:
        target_dir.relative_to(root)
    except Exception:
        return GitIgnoreContext(False, root, "", sm_paths)

    repo_prefix = str(target_dir.relative_to(root))
    if repo_prefix == ".":
        repo_prefix = ""
    return GitIgnoreContext(True, root, repo_prefix, sm_paths)


def is_git_ignored(rel: str, ctx: GitIgnoreContext) -> bool:
    # Never query gitignore inside submodules
    if is_in_submodule(rel, ctx.submodule_paths):
        return False

    if not ctx.use_git_ignore or ctx.git_root is None:
        return False

    candidate = f"{ctx.repo_prefix}/{rel}" if ctx.repo_prefix else rel

    # git check-ignore -q -- <path>
    cp = _run_git(
        ["check-ignore", "-q", "--", candidate], cwd=ctx.git_root, check=False
    )
    return cp.returncode == 0


def include_path(
    rel: str,
    policy: Policy,
    important_patterns: Sequence[str],
    notimportant_patterns: Sequence[str],
    git_ctx: GitIgnoreContext,
) -> bool:
    if not rel:
        return True

    # Always exclude .git
    if rel == ".git" or rel.startswith(".git/"):
        return False

    # Skip submodule contents unless explicitly important
    if is_in_submodule(rel, git_ctx.submodule_paths) and not is_explicitly_important(
        rel, important_patterns
    ):
        return False

    # Important always included
    if is_explicitly_important(rel, important_patterns):
        return True

    # Respect notImportant when enabled
    if policy.respect_notimportant and matches_patterns(rel, notimportant_patterns):
        return False

    # Respect gitignore when enabled
    if policy.respect_gitignore and is_git_ignored(rel, git_ctx):
        return False

    return True


def should_dump_contents(
    rel: str, policy: Policy, important_patterns: Sequence[str]
) -> bool:
    if is_explicitly_important(rel, important_patterns):
        return True
    return policy.dump_file_contents


def is_default_ignored_dir(rel: str) -> bool:
    for d in DEFAULT_IGNORE_DIRS:
        if rel.startswith(d + "/"):
            return True
    return False


def is_default_metadata_file(rel: str) -> bool:
    return rel in DEFAULT_METADATA_IGNORE


def iter_all_files(target_dir: Path) -> Iterable[Path]:
    # Single filesystem pass: os.walk
    # (We still yield all files and filter later, like the bash script did.)
    for root, dirs, files in os.walk(target_dir):
        # Do not prune here (to keep "single pass" semantics similar to find),
        # except we can safely skip descending into .git to save time.
        if ".git" in dirs:
            dirs.remove(".git")
        for name in files:
            yield Path(root) / name


def _read_text_or_binary_marker(p: Path) -> str:
    # Equivalent of: grep -Iq . -- "$file"
    # We'll detect binary by checking for NUL bytes in a sample.
    try:
        with p.open("rb") as f:
            chunk = f.read(8192)
        if b"\x00" in chunk:
            return "[binary file omitted]"
        # try utf-8, fallback replace
        return p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return "[binary file omitted]"


def export_context(
    target_dir: Path,
    verbosity: int = 0,
    output_base_dir: Optional[Path] = None,
) -> Path:
    if verbosity not in VERBOSITY_POLICY:
        raise ValueError(f"invalid verbosity: {verbosity}")

    policy = VERBOSITY_POLICY[verbosity]

    project_name = target_dir.name
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    if output_base_dir is None:
        output_base_dir = Path.home() / "context-export" / "out"

    output_dir = output_base_dir / project_name
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"context_{timestamp}.txt"

    config_file = target_dir / ".project.env"
    important_patterns, notimportant_patterns = load_project_env(config_file)

    git_ctx = build_gitignore_context(target_dir, policy.respect_gitignore)

    # Collect files and group by top-level directory
    section_contents: Dict[str, List[str]] = {}
    root_section = "(root files)"

    files_listed_count = 0

    for path in iter_all_files(target_dir):
        try:
            rel = path.relative_to(target_dir).as_posix()
        except Exception:
            continue
        if not rel or rel == ".":
            continue

        # Default structural ignores (unless important)
        if is_default_ignored_dir(rel) and not is_explicitly_important(
            rel, important_patterns
        ):
            continue

        # Default metadata ignores (verbosity-dependent)
        if (
            (not policy.ignore_default_metadata)
            and is_default_metadata_file(rel)
            and not is_explicitly_important(rel, important_patterns)
        ):
            continue

        # User-defined inclusion policy
        if not include_path(
            rel, policy, important_patterns, notimportant_patterns, git_ctx
        ):
            continue

        files_listed_count += 1

        # Section assignment
        section = rel.split("/", 1)[0] if "/" in rel else root_section
        section_contents.setdefault(section, []).append(rel)

    # Determine section order
    other_sections = sorted([s for s in section_contents.keys() if s != root_section])

    ordered_files: List[str] = []
    if root_section in section_contents:
        ordered_files.extend(sorted(section_contents[root_section]))
    for s in other_sections:
        ordered_files.extend(sorted(section_contents[s]))

    # Write header and file list
    with output_file.open("w", encoding="utf-8", errors="replace") as out:
        out.write("=== PROJECT ROOT ===\n")
        out.write(str(target_dir) + "\n\n")
        out.write("=== FILE LIST (RELATIVE TO PROJECT ROOT) ===\n")

        out.write("\n=== FILTERING RULES ===\n")
        out.write(f"Verbosity level: {verbosity}\n")
        out.write(
            f"- gitignore: {'respected' if policy.respect_gitignore else 'ignored'}\n"
        )
        out.write(
            f"- notImportant: {'respected' if policy.respect_notimportant else 'ignored'}\n"
        )
        out.write("- important: always included\n")
        out.write("- .git: always excluded\n\n")

        # Root section first
        def print_section(section: str) -> None:
            files = section_contents.get(section)
            if not files:
                return
            out.write(f"\n-- {section} --\n")
            for f in sorted(files):
                out.write(f + "\n")

        print_section(root_section)
        for s in other_sections:
            print_section(s)

        out.write("\n")

        # Contents
        files_dumped_count = 0
        if should_dump_contents("__check__", policy, important_patterns):
            out.write("=== FILE CONTENTS (FILTERED) ===\n")

        dumped_any = False
        for rel in ordered_files:
            if not should_dump_contents(rel, policy, important_patterns):
                continue
            dumped_any = True
            files_dumped_count += 1
            out.write(f"=== FILE: {rel} ===\n")
            content = _read_text_or_binary_marker(target_dir / rel)
            out.write(content)
            out.write("\n\n")

        if not dumped_any:
            out.write("=== FILE CONTENTS (FILTERED) ===\n")
            out.write("(no file contents included at this verbosity)\n")

        out.write("\n=== SUMMARY ===\n")
        out.write(f"Files listed: {files_listed_count}\n")
        out.write(f"Files with contents dumped: {files_dumped_count}\n")
        out.write(f"Verbosity level: {verbosity}\n")
        if verbosity == 0:
            out.write("Content policy: paths only + [important]\n")
        elif verbosity == 1:
            out.write("Content policy: non-ignored files\n")
        elif verbosity == 2:
            out.write("Content policy: all except [notImportant]\n")
        else:
            out.write("Content policy: everything except .git\n")

    return output_file


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(add_help=True)
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "-v",
        dest="verbosity",
        action="store_const",
        const=1,
        help="dump non-ignored files",
    )
    g.add_argument(
        "-vv",
        dest="verbosity",
        action="store_const",
        const=2,
        help="dump all except [notImportant]",
    )
    g.add_argument(
        "-vvv",
        dest="verbosity",
        action="store_const",
        const=3,
        help="dump everything except .git",
    )
    p.set_defaults(verbosity=0)
    return p.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    target_dir = Path.cwd()
    out_path = export_context(target_dir=target_dir, verbosity=int(args.verbosity))
    print("Complete.")
    print("Output written to:")
    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
