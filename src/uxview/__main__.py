from __future__ import annotations

import argparse
import sys
from pathlib import Path

from uxview.render.models import RenderMode

# Command-line value -> render mode; the keys are also the accepted values.
_RENDER_MODES = {"points": RenderMode.POINTS, "polygons": RenderMode.POLYGONS}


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
    parser.add_argument(
        "--render",
        type=str.lower,
        choices=tuple(_RENDER_MODES),
        default="polygons",
        metavar="{points,polygons}",
        help=(
            'how cells are drawn at startup: "polygons" fills each cell (best for '
            'coarse grids), "points" draws one pixel per cell center (much faster '
            "on very large grids). Can be changed later in the window. "
            "Default: polygons"
        ),
    )
    # Intermixed, so the option also works between file names
    # (`uxview grid.nc --render points data.nc`).
    args = parser.parse_intermixed_args(argv)
    args.render = _RENDER_MODES[args.render]
    return args


def main() -> None:
    args = parse_args(sys.argv[1:])
    # Imported only after parsing: it loads Qt, uxarray and datashader (about 2 s),
    # which a mistyped option should not have to wait for.
    from uxview.app import run

    sys.exit(run(argv=sys.argv[:1], files=args.files or None, render_mode=args.render))


if __name__ == "__main__":
    main()
