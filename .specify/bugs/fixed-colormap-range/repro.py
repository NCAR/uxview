"""End-to-end reproduction of the fixed-colormap-range bug on the real MainWindow.

Follows assessment.md's steps (open, zoom, pan, change time step) offscreen and
prints, at each step, the range handed to the colorbar and the color of one
fixed data cell. With the bug, both change; with the fix, neither does.

Usage: python repro.py <src dir under test> <empty output dir>
"""

from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SRC = sys.argv[1]
OUT = sys.argv[2]
sys.path[:0] = [SRC, os.path.dirname(SRC)]  # code under test, then its repo root

import numpy as np  # noqa: E402
import uxarray as ux  # noqa: E402
import xarray as xr  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from tests.data.grids import make_global_face_vertices  # noqa: E402

import uxview.main_window as mw  # noqa: E402

PROBE = (11.0, 41.0)  # center of the 2-degree cell 10..12 E, 40..42 N


def write_dataset() -> tuple[str, str]:
    """A 2-degree global grid; temperature = 30*cos(lat) + 10*t over 3 time steps,
    so every time step has a different range."""
    vertices = make_global_face_vertices(2.0)
    grid_path, data_path = f"{OUT}/grid.nc", f"{OUT}/data.nc"
    ux.Grid.from_face_vertices(vertices, latlon=True).to_xarray().to_netcdf(grid_path)
    lat = vertices[:, :, 1].mean(axis=1)
    temperature = np.stack([np.cos(np.radians(lat)) * 30 + 10 * t for t in range(3)])
    xr.Dataset(
        {"temperature": (("time", "n_face"), temperature.astype("float32"))},
        coords={"time": [0, 1, 2]},
    ).to_netcdf(data_path)
    return grid_path, data_path


def main() -> None:
    print("using", mw.__file__)
    grid_path, data_path = write_dataset()
    app = QApplication([])

    colorbar_ranges: list[tuple[float, ...]] = []
    real_render_colorbar = mw.render_colorbar

    def recording_render_colorbar(cmap, value_range, *args, **kwargs):
        colorbar_ranges.append(tuple(round(v, 3) for v in value_range))
        return real_render_colorbar(cmap, value_range, *args, **kwargs)

    mw.render_colorbar = recording_render_colorbar

    window = mw.MainWindow()
    window.resize(900, 600)
    window.show()
    app.processEvents()

    shown = []
    real_display = window._plot_view.display_result

    def recording_display(result):
        shown.append(result)
        real_display(result)

    window._plot_view.display_result = recording_display

    def color_at(x: float, y: float) -> tuple[int, int, int]:
        result = shown[-1]
        image = result.image
        (x0, x1), (y0, y1) = result.x_range, result.y_range
        px = int((x - x0) / (x1 - x0) * image.width())
        py = int((y1 - y) / (y1 - y0) * image.height())
        c = image.pixelColor(px, py)
        return (c.red(), c.green(), c.blue())

    def wait_for_background_render() -> None:
        for _ in range(200):
            app.processEvents()
            if not window._raster_engine._pool.activeThreadCount():
                app.processEvents()
                return
            time.sleep(0.01)

    def report(step: str, with_color: bool = True) -> None:
        line = f"{step:<17}colorbar {colorbar_ranges[-1]}"
        if with_color:
            line += f" probe colour {color_at(*PROBE)}"
        print(line)

    window.open_paths([grid_path, data_path])
    report("1-2 open:")
    window._plot_view.viewport_changed.emit((5.0, 17.0), (35.0, 47.0), 600, 600)
    wait_for_background_render()
    report("3   zoom:")
    window._plot_view.viewport_changed.emit((8.0, 20.0), (38.0, 50.0), 600, 600)
    wait_for_background_render()
    report("4a  pan:")
    window._time_step_selector._combo.setCurrentIndex(2)
    report("4b  time step 2:", with_color=False)
    if hasattr(window, "_recalculate_range_button"):
        window._recalculate_range_button.click()
        report("    recalculate:", with_color=False)


if __name__ == "__main__":
    main()
