from __future__ import annotations

import argparse
import sys
from pathlib import Path

from uxview.app import run


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="uxview",
        description=(
            "View a single variable and time step from an unstructured-grid "
            "dataset. FILES is either one combined grid+data file, or a grid "
            "file followed by one or more data files."
        ),
    )
    parser.add_argument(
        "files",
        nargs="*",
        type=Path,
        metavar="FILES",
        help="dataset file(s) to open on startup",
    )
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args(sys.argv[1:])
    sys.exit(run(argv=sys.argv[:1], files=args.files or None))


if __name__ == "__main__":
    main()
