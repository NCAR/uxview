"""Render polygon-mode reference images for the SC-004 regression test.

Run from the repository root at the commit *before* the point-render feature:

    python -m tests.data.make_polygon_golden

To regenerate after a datashader/numba/matplotlib upgrade, check out that commit
and rerun this script (test_raster.py skips the byte comparison on a mismatch).
"""

from __future__ import annotations

import json
import platform
from pathlib import Path

import datashader
import matplotlib
import numba
from PySide6.QtGui import QImage

from tests.data.grids import make_global_dataset
from uxview.render.models import RasterRequest
from uxview.render.raster import full_extent, rasterize

DATA_DIR = Path(__file__).parent
PROJECTIONS = ("PlateCarree", "Orthographic")
WIDTH, HEIGHT = 200, 100
COLORMAP = "viridis"
STEP_DEG = 5.0


def golden_image_path(projection: str) -> Path:
    return DATA_DIR / f"polygon_golden_{projection}.png"


GOLDEN_JSON = DATA_DIR / "polygon_golden_value_ranges.json"


def environment() -> dict[str, str]:
    return {
        "datashader": datashader.__version__,
        "numba": numba.__version__,
        "matplotlib": matplotlib.__version__,
        "machine": platform.machine(),
    }


def rgba_bytes(image: QImage) -> bytes:
    """Raw RGBA8888 pixel bytes, comparable between a fresh render and a loaded PNG."""
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    return bytes(rgba.constBits())[: rgba.sizeInBytes()]


def render(projection: str):
    dataset = make_global_dataset(STEP_DEG)
    x_range, y_range = full_extent(dataset, projection)
    return rasterize(
        RasterRequest(
            dataset=dataset,
            variable=dataset.variables[0],
            time_step=dataset.time_steps[0],
            x_range=x_range,
            y_range=y_range,
            plot_width=WIDTH,
            plot_height=HEIGHT,
            colormap=COLORMAP,
            projection=projection,
        )
    )


def main() -> None:
    value_ranges = {}
    for projection in PROJECTIONS:
        result = render(projection)
        if not result.image.save(str(golden_image_path(projection)), "PNG"):
            raise SystemExit(f"could not write {golden_image_path(projection)}")
        value_ranges[projection] = list(result.value_range)
    GOLDEN_JSON.write_text(
        json.dumps({"environment": environment(), "value_ranges": value_ranges}, indent=2) + "\n"
    )
    print(f"wrote {len(PROJECTIONS)} images and {GOLDEN_JSON.name}")


if __name__ == "__main__":
    main()
