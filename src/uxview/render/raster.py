from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import datashader as ds
import datashader.transfer_functions as tf
import matplotlib as mpl
import numpy as np
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from uxview.render.models import RasterRequest, RasterResult, ZoomRasterRequest
from uxview.render.projection import get_projection
from uxview.render.qimage import to_qimage

if TYPE_CHECKING:
    from uxview.data.dataset import Dataset
    from uxview.data.models import TimeStep, Variable


def full_extent(
    dataset: Dataset, projection: str
) -> tuple[tuple[float, float], tuple[float, float]]:
    """The dataset grid's full spatial extent under the given projection, in the
    same coordinate space `rasterize()` renders in (i.e. `to_geodataframe()`'s
    coordinates) -- used for the initial default view, as the "zoom out to
    everything" target, and to reset the view whenever the projection changes
    (a previous extent's coordinates are meaningless in a new projection).
    """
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
    geodataframe: Any,
    variable_name: str,
    colormap: str,
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    plot_width: int,
    plot_height: int,
) -> RasterResult:
    """Aggregate an already-built geodataframe to an image at one view extent.

    Pipeline (research.md §2): a raw `datashader.Canvas.polygons()` aggregation
    -> `shade()` -> QImage. No HoloViews/Bokeh object is ever constructed. Pure
    numpy/numba/PIL -- safe to run on a background thread (unlike
    `build_geodataframe()` above).
    """
    canvas = ds.Canvas(
        plot_width=plot_width,
        plot_height=plot_height,
        x_range=x_range,
        y_range=y_range,
    )
    aggregate = canvas.polygons(geodataframe, geometry="geometry", agg=ds.mean(variable_name))

    values = aggregate.values
    if np.all(np.isnan(values)):
        value_range = (math.nan, math.nan)
    else:
        value_range = (float(np.nanmin(values)), float(np.nanmax(values)))

    shaded = tf.shade(aggregate, cmap=mpl.colormaps[colormap], how="linear")
    image = to_qimage(shaded.to_pil())

    return RasterResult(
        image=image,
        value_range=value_range,
        x_range=x_range,
        y_range=y_range,
    )


def rasterize(request: RasterRequest) -> RasterResult:
    """Render one (variable, time step) at one view extent to a QImage.

    MAIN-THREAD ONLY (see `build_geodataframe()`). Used for opening a dataset
    and for variable/time-step/colormap/projection changes, which already
    render synchronously on the main thread. Pan/zoom uses `RasterEngine`
    instead, which only ever runs `aggregate_and_shade()` on its background
    thread, never this function.
    """
    geodataframe = build_geodataframe(
        request.dataset, request.variable, request.time_step, request.projection
    )
    return aggregate_and_shade(
        geodataframe,
        request.variable.name,
        request.colormap,
        request.x_range,
        request.y_range,
        request.plot_width,
        request.plot_height,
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
            request.geodataframe,
            request.variable_name,
            request.colormap,
            request.x_range,
            request.y_range,
            request.plot_width,
            request.plot_height,
        )
        self._signals.finished.emit(result, self._generation)


class RasterEngine(QObject):
    """Runs `aggregate_and_shade()` on a background `QThreadPool` so pan/zoom
    never blocks the GUI thread, discarding results from superseded requests
    (contracts/raster-engine.md: a stale in-flight aggregation must never
    overwrite a newer one) via a monotonically increasing generation counter.

    Deliberately takes a `ZoomRasterRequest` (an already-built geodataframe),
    not a `RasterRequest` -- building the geodataframe touches cartopy/PROJ,
    which is not safe to run off the main thread (see raster.py's
    `build_geodataframe()` docstring). The caller is responsible for building
    the geodataframe on the main thread whenever the dataset, variable, time
    step, or projection changes, and reusing it across pan/zoom.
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
