from __future__ import annotations

import argparse
import sys

from .core import run


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="context-export",
        description="Export important project files into an output suitable for LLM context.",
    )
    p.add_argument(
        "--project-root", default=".", help="Project root directory (default: .)"
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    print(run(project_root=args.project_root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
