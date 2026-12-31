from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from PySide6.QtGui import QImage

    from uxview.data.dataset import Dataset
    from uxview.data.models import TimeStep, Variable
    from uxview.render.outlines import ProjectedOutlines


class RenderMode(StrEnum):
    """How cell values are drawn (data-model.md): filled cell shapes, or one
    one-pixel point at each cell's center."""

    POLYGONS = "Polygons"
    POINTS = "Points"


DEFAULT_RENDER_MODE = RenderMode.POLYGONS

ColorbarExtend = Literal["neither", "min", "max", "both"]
"""Which ends of a fixed color range visible values fell outside of (matplotlib's
colorbar `extend` values)."""


@dataclass(frozen=True)
class RasterRequest:
    """One unit of 'please rasterize this' work (data-model.md).

    MAIN-THREAD ONLY: `rasterize()` builds a geodataframe from this request,
    which touches cartopy/PROJ (see render/raster.py). Pan/zoom uses
    `ZoomRasterRequest` instead, which is safe off the main thread.
    """

    dataset: Dataset
    variable: Variable
    time_step: TimeStep
    x_range: tuple[float, float]
    y_range: tuple[float, float]
    plot_width: int
    plot_height: int
    colormap: str
    projection: str
    render_mode: RenderMode = RenderMode.POLYGONS
    value_range: tuple[float, float] | None = None
    """Fixed color-scale range; `None` stretches to the visible data."""


@dataclass(frozen=True)
class ZoomRasterRequest:
    """One unit of background-thread-safe "please re-aggregate this" work, used
    exclusively for pan/zoom (User Story 3). Carries an already-built frame,
    produced on the main thread whenever the dataset/variable/time-step/
    projection/render mode changes, instead of a `Dataset`/`Variable`/`TimeStep`,
    since building it is the one part of the pipeline that is not safe to run on
    a background thread. `frame` is the polygon geodataframe from
    `build_geodataframe()` in POLYGONS mode, or the point frame from
    `render.points.build_point_frame()` in POINTS mode.
    """

    frame: Any
    render_mode: RenderMode
    variable_name: str
    colormap: str
    x_range: tuple[float, float]
    y_range: tuple[float, float]
    plot_width: int
    plot_height: int
    value_range: tuple[float, float] | None = None
    """Fixed color-scale range; `None` stretches to the visible data."""
    outlines: ProjectedOutlines | None = None
    """Continent outlines to draw over the data, already projected on the main
    thread; `None` draws none."""


@dataclass(frozen=True)
class RasterResult:
    """Output of the rendering pipeline (data-model.md), consumed by PlotView."""

    image: QImage
    value_range: tuple[float, float]
    """The range the colors were scaled to (the fixed range when one was given)."""
    x_range: tuple[float, float]
    y_range: tuple[float, float]
    extend: ColorbarExtend = "neither"
    """Which ends of a fixed range visible values fell outside of and were drawn
    in the end color: "neither", "min", "max" or "both" (matplotlib's colorbar
    `extend` values)."""
