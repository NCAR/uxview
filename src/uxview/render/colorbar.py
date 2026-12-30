from __future__ import annotations

import matplotlib
import matplotlib.colors as mcolors
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colorbar import Colorbar
from matplotlib.figure import Figure
from PIL import Image
from PySide6.QtGui import QImage

from uxview.render.models import ColorbarExtend
from uxview.render.qimage import to_qimage

_DPI = 100


def render_colorbar(
    cmap_name: str,
    value_range: tuple[float, float],
    width_px: int,
    height_px: int,
    extend: ColorbarExtend = "neither",
) -> QImage:
    """A vertical, tick-labeled colorbar for the given colormap and data range.

    `extend` ("neither", "min", "max", "both") draws an arrow at each end where
    visible data lies outside the range and is clamped to that end's color.

    Returns a fully transparent image if `value_range` has no valid data (e.g.
    the current view contains no faces) -- there is nothing meaningful to label
    a colorbar with in that case (mirrors rasterize()'s "never raise" contract).
    """
    width_px = max(width_px, 1)
    height_px = max(height_px, 1)
    vmin, vmax = value_range
    if not (np.isfinite(vmin) and np.isfinite(vmax)):
        return _blank_image(width_px, height_px)
    if vmin == vmax:
        vmin, vmax = vmin - 0.5, vmax + 0.5

    figure = Figure(figsize=(width_px / _DPI, height_px / _DPI), dpi=_DPI)
    figure.patch.set_alpha(0.0)
    canvas = FigureCanvasAgg(figure)
    ax = figure.add_axes((0.35, 0.06, 0.3, 0.88))
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
    Colorbar(
        ax,
        cmap=matplotlib.colormaps[cmap_name],
        norm=norm,
        orientation="vertical",
        extend=extend,
    )

    canvas.draw()
    buffer = np.asarray(canvas.buffer_rgba())
    return to_qimage(Image.fromarray(buffer, mode="RGBA"))


def _blank_image(width_px: int, height_px: int) -> QImage:
    return to_qimage(Image.new("RGBA", (width_px, height_px), (0, 0, 0, 0)))
