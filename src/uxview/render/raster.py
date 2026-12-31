from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import datashader as ds
import datashader.transfer_functions as tf
import matplotlib as mpl
import numpy as np
from PIL import Image
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from uxview.render.models import (
    ColorbarExtend,
    RasterRequest,
    RasterResult,
    RenderMode,
    ZoomRasterRequest,
)
from uxview.render.outlines import ProjectedOutlines, draw_outlines
from uxview.render.points import CellCenters, build_cell_centers, build_point_frame
from uxview.render.projection import get_projection
from uxview.render.qimage import to_qimage

if TYPE_CHECKING:
    from uxview.data.dataset import Dataset
    from uxview.data.models import TimeStep, Variable


def full_extent(
    dataset: Dataset,
    projection: str,
    render_mode: RenderMode = RenderMode.POLYGONS,
    centers: CellCenters | None = None,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """The dataset grid's full spatial extent under the given projection, in the
    same coordinate space `rasterize()` renders in (i.e. `to_geodataframe()`'s
    coordinates) -- used for the initial default view, as the "zoom out to
    everything" target, and to reset the view whenever the projection changes
    (a previous extent's coordinates are meaningless in a new projection).

    In POINTS mode it is the bounds of the projected cell centers, so point mode
    never pays for a polygon build (research.md section 6). `centers` is built if
    not given (main thread only, as for `build_cell_centers()`).
    """
    if render_mode is RenderMode.POINTS:
        if centers is None:
            centers = build_cell_centers(dataset, projection)
        return (
            (float(centers.x.min()), float(centers.x.max())),
            (float(centers.y.min()), float(centers.y.max())),
        )
    min_x, min_y, max_x, max_y = dataset.uxds.uxgrid.to_geodataframe(
        periodic_elements="exclude", projection=get_projection(projection)
    ).geometry.total_bounds
    return (float(min_x), float(max_x)), (float(min_y), float(max_y))


def build_geodataframe(
    dataset: Dataset, variable: Variable, time_step: TimeStep, projection: str
) -> Any:
    """Slice the dataset to one (variable, time step) and reproject its faces.

    MAIN-THREAD ONLY: this calls UXarray's `to_geodataframe(projection=...)`,
    which invokes cartopy/PROJ's coordinate transform. That native code is not
    safe to call from a background thread -- empirically, doing so segfaults
    intermittently (confirmed via a minimal QThreadPool repro), regardless of
    whether UXarray's internal geodataframe cache is warm. `aggregate_and_shade()`
    below is the only part of the pipeline safe to run off the main thread; see
    `RasterEngine`, which enforces this split for pan/zoom.
    """
    da = dataset.uxds[variable.name]
    if variable.has_time_dimension:
        da = da.isel({dataset.time_dim: time_step.index})
    return da.to_geodataframe(periodic_elements="exclude", projection=get_projection(projection))


def aggregate_and_shade(
    frame: Any,
    render_mode: RenderMode,
    variable_name: str,
    colormap: str,
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    plot_width: int,
    plot_height: int,
    value_range: tuple[float, float] | None = None,
    outlines: ProjectedOutlines | None = None,
) -> RasterResult:
    """Aggregate an already-built frame to an image at one view extent.

    `value_range` fixes the color scale: values map to colors by it, not by what
    happens to be in view, so pan/zoom never recolors the data. Values outside it
    are drawn in the end colors, and `RasterResult.extend` says which ends were
    hit. Without it (or with a NaN range) the scale stretches to the min/max of
    the aggregated view, the pre-fix behavior kept for callers that pass none.

    Pipeline (research.md §2): a raw `datashader.Canvas.polygons()` aggregation of
    the polygon geodataframe (POLYGONS), or `Canvas.points()` of the point frame
    with no spreading, so each cell center fills one pixel (POINTS) -> `shade()`
    -> QImage. No HoloViews/Bokeh object is ever constructed.

    `outlines`, when given, draws the continent outlines at the detail level
    for this view as 1-pixel opaque black lines on top of the data and over
    empty areas alike (feature 004; see `render.outlines.draw_outlines`). Without them the image
    is exactly what it was before outlines existed. Pure
    numpy/numba/PIL -- safe to run on a background thread (unlike
    `build_geodataframe()` and `build_cell_centers()`).
    """
    canvas = ds.Canvas(
        plot_width=plot_width,
        plot_height=plot_height,
        x_range=x_range,
        y_range=y_range,
    )
    if render_mode is RenderMode.POINTS:
        aggregate = canvas.points(frame, "x", "y", agg=ds.mean(variable_name))
    else:
        aggregate = canvas.polygons(frame, geometry="geometry", agg=ds.mean(variable_name))

    values = aggregate.values
    has_data = not np.all(np.isnan(values))
    cmap = mpl.colormaps[colormap]
    extend: ColorbarExtend = "neither"
    if value_range is not None and math.isfinite(value_range[0]) and math.isfinite(value_range[1]):
        vmin, vmax = value_range
        # A constant range has no span to stretch over; widen it the same way
        # render_colorbar() does so the data is still drawn, mid-scale.
        span = (vmin - 0.5, vmax + 0.5) if vmin == vmax else (vmin, vmax)
        shaded = tf.shade(aggregate, cmap=cmap, how="linear", span=span)
        if has_data:
            below = float(np.nanmin(values)) < vmin
            above = float(np.nanmax(values)) > vmax
            if below and above:
                extend = "both"
            elif below:
                extend = "min"
            elif above:
                extend = "max"
        value_range = (float(vmin), float(vmax))
    else:
        if has_data:
            value_range = (float(np.nanmin(values)), float(np.nanmax(values)))
        else:
            value_range = (math.nan, math.nan)
        shaded = tf.shade(aggregate, cmap=cmap, how="linear")
    pil_image = shaded.to_pil()
    if outlines is not None:
        layer = draw_outlines(outlines, x_range, y_range, plot_width, plot_height)
        pil_image = Image.alpha_composite(pil_image.convert("RGBA"), layer)
    image = to_qimage(pil_image)

    return RasterResult(
        image=image,
        value_range=value_range,
        x_range=x_range,
        y_range=y_range,
        extend=extend,
    )


def rasterize(request: RasterRequest) -> RasterResult:
    """Render one (variable, time step) at one view extent to a QImage.

    MAIN-THREAD ONLY (see `build_geodataframe()`). Used for opening a dataset
    and for variable/time-step/colormap/projection changes, which already
    render synchronously on the main thread. Pan/zoom uses `RasterEngine`
    instead, which only ever runs `aggregate_and_shade()` on its background
    thread, never this function.
    """
    frame: Any
    if request.render_mode is RenderMode.POINTS:
        centers = build_cell_centers(request.dataset, request.projection)
        frame = build_point_frame(request.dataset, request.variable, request.time_step, centers)
    else:
        frame = build_geodataframe(
            request.dataset, request.variable, request.time_step, request.projection
        )
    return aggregate_and_shade(
        frame,
        request.render_mode,
        request.variable.name,
        request.colormap,
        request.x_range,
        request.y_range,
        request.plot_width,
        request.plot_height,
        request.value_range,
    )


class _JobSignals(QObject):
    finished = Signal(object, int)  # RasterResult, generation


class _RasterJob(QRunnable):
    def __init__(self, request: ZoomRasterRequest, generation: int, signals: _JobSignals) -> None:
        super().__init__()
        self._request = request
        self._generation = generation
        self._signals = signals

    def run(self) -> None:
        request = self._request
        result = aggregate_and_shade(
            request.frame,
            request.render_mode,
            request.variable_name,
            request.colormap,
            request.x_range,
            request.y_range,
            request.plot_width,
            request.plot_height,
            request.value_range,
            request.outlines,
        )
        self._signals.finished.emit(result, self._generation)


class RasterEngine(QObject):
    """Runs `aggregate_and_shade()` on a background `QThreadPool` so pan/zoom
    never blocks the GUI thread, discarding results from superseded requests
    (contracts/raster-engine.md: a stale in-flight aggregation must never
    overwrite a newer one) via a monotonically increasing generation counter.

    Deliberately takes a `ZoomRasterRequest` (an already-built frame), not a
    `RasterRequest` -- building either frame touches cartopy/PROJ,
    which is not safe to run off the main thread (see raster.py's
    `build_geodataframe()` docstring). The caller is responsible for building
    the frame on the main thread whenever the dataset, variable, time
    step, projection, or render mode changes, and reusing it across pan/zoom.
    """

    result_ready = Signal(object)  # RasterResult

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance()
        self._generation = 0
        self._signals = _JobSignals()
        self._signals.finished.connect(self._on_job_finished)

    def submit(self, request: ZoomRasterRequest) -> None:
        self._generation += 1
        job = _RasterJob(request, self._generation, self._signals)
        self._pool.start(job)

    def _on_job_finished(self, result: RasterResult, generation: int) -> None:
        if generation == self._generation:
            self.result_ready.emit(result)
