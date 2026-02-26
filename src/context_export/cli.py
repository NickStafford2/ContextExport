# src/context_export/cli.py

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

from .core import run
from .config import write_sample_config


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="context-export",
        description="Export important project files into an output suitable for LLM context.",
    )
    p.add_argument(
        "--project-root",
        default=".",
        help="Project root directory (default: .)",
    )
    p.add_argument(
        "--out",
        default=None,
        help=(
            "Write output to this file instead of stdout. "
            "Uses an atomic replace so you don't end up with a half-written file if the program fails."
        ),
    )
    p.add_argument(
        "--make-config",
        action="store_true",
        help="Create a starter context-export.toml in the project root (will not overwrite).",
    )
    try:
        import argcomplete  # type: ignore

        argcomplete.autocomplete(p)
    except Exception:
        pass
    return p


def write_text_atomic(out_path: Path, text: str) -> None:
    """
    Write text to out_path atomically.

    Why do this instead of letting the user do `> out.txt`?
    - Shell redirection writes directly to the destination file.
      If the program crashes, errors, or is interrupted mid-run, you can be left with a
      partially written (corrupted) output and you've lost the previous good file.
    - Atomic write pattern: write a temp file first, then replace the destination at the end.
      On the same filesystem, the final rename/replace is atomic, so you get either:
        (a) the old complete file, or (b) the new complete file — never half a file.

    Implementation details:
    - Temp file is created in the same directory as the destination to ensure atomic replace.
    - os.replace() overwrites safely across platforms.
    - fsync() makes it more robust against sudden power loss (optional, but cheap insurance).
    """
    out_path = out_path.resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(
        prefix=out_path.name + ".tmp-",
        dir=str(out_path.parent),  # same directory => same filesystem => atomic replace
        text=True,
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, out_path)  # atomic on same filesystem; replaces if exists
    finally:
        # If anything failed before os.replace(), clean up the temp file.
        # If os.replace() succeeded, tmp_name no longer exists.
        try:
            os.remove(tmp_name)
        except FileNotFoundError:
            pass


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.make_config:
        root = Path(args.project_root).resolve()
        try:
            path = write_sample_config(root)
        except FileExistsError as e:
            print(str(e), file=sys.stderr)
            return 2
        except Exception as e:
            print(f"Failed to write sample config: {e}", file=sys.stderr)
            return 1

        print(path.as_posix())
        return 0

    text = run(project_root=args.project_root)

    if args.out:
        write_text_atomic(Path(args.out), text)
    else:
        print(text)

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
