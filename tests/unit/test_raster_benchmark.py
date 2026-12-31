from __future__ import annotations

import time

import numpy as np
import pytest
import uxarray as ux
import xarray as xr

from uxview.data.dataset import Dataset
from uxview.data.models import Variable
from uxview.render.models import RasterRequest, RenderMode
from uxview.render.points import build_cell_centers, build_point_frame
from uxview.render.raster import (
    aggregate_and_shade,
    build_geodataframe,
    full_extent,
    rasterize,
)

# A "representative" dataset per plan.md's Performance Requirements gate: large
# enough that a naive per-face vector render would be noticeably slow, small
# enough to keep this test fast. research.md §4 targets well under 1s for
# pan/zoom re-aggregation; this asserts a generous 3s ceiling (matching SC-002)
# to stay robust on slower CI machines while still catching a real regression.
#
# Note: datashader's polygon aggregation is numba-jit-compiled, so the *first*
# call in a process pays a one-time ~1.2s compilation cost; every subsequent
# call on the same process (i.e. every pan/zoom after the app's first render)
# takes ~5ms. This test's budget accounts for that one-time cost; the app does
# not currently pre-warm the JIT at startup (a reasonable future optimization
# if the first-plot latency ever becomes a concern in practice).
_GRID_SIDE = 60  # 3,600 faces
_PERFORMANCE_BUDGET_SECONDS = 3.0


def _make_large_face_vertices(side: int) -> list:
    faces = []
    for i in range(side):
        for j in range(side):
            x0, y0 = float(i), float(j)
            x1, y1 = x0 + 1.0, y0 + 1.0
            faces.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    return faces


@pytest.fixture(scope="module")
def large_dataset() -> Dataset:
    grid = ux.Grid.from_face_vertices(_make_large_face_vertices(_GRID_SIDE), latlon=True)
    n_face = grid.n_face
    rng = np.random.default_rng(0)
    xrds = xr.Dataset({"temperature": (("n_face",), rng.random(n_face).astype("float32"))})
    uxds = ux.UxDataset(xrds, uxgrid=grid)
    variable = Variable(name="temperature", display_name="temperature", has_time_dimension=False)
    return Dataset(
        source_paths=[],
        label="synthetic-large",
        uxds=uxds,
        variables=[variable],
        time_steps=[],
        time_dim=None,
    )


def test_rasterize_meets_performance_budget_on_representative_dataset(large_dataset):
    from uxview.data.models import TimeStep

    x_range, y_range = full_extent(large_dataset, "PlateCarree")
    request = RasterRequest(
        dataset=large_dataset,
        variable=large_dataset.variables[0],
        time_step=TimeStep(index=0, label="single"),
        x_range=x_range,
        y_range=y_range,
        plot_width=800,
        plot_height=600,
        colormap="viridis",
        projection="PlateCarree",
    )

    start = time.perf_counter()
    result = rasterize(request)
    elapsed = time.perf_counter() - start

    assert not result.image.isNull()
    assert elapsed < _PERFORMANCE_BUDGET_SECONDS, (
        f"rasterize() took {elapsed:.2f}s for a {_GRID_SIDE * _GRID_SIDE}-face "
        f"dataset, exceeding the {_PERFORMANCE_BUDGET_SECONDS}s budget"
    )


# -- Point rendering mode (002): ~1M-cell benchmarks for SC-001..SC-003 --------
#
# Marked `slow` (excluded from the default run): building the grid alone takes
# ~9 s. Run on the benchmark machine with `pytest -m slow ... -s`; the printed
# numbers go in the PR description (constitution: Performance gate).

_BIG_STEP_DEG = 0.25  # 1440 x 720 = 1,036,800 cells
_BIG_PROJECTION = "PlateCarree"
_BIG_WIDTH, _BIG_HEIGHT = 1000, 600


def _timed(fn):
    start = time.perf_counter()
    value = fn()
    return value, time.perf_counter() - start


def _warm_point_jit() -> None:
    import pandas as pd

    tiny = pd.DataFrame({"x": [0.0, 1.0], "y": [0.0, 1.0], "v": [0.0, 1.0]})
    aggregate_and_shade(tiny, RenderMode.POINTS, "v", "viridis", (0, 1), (0, 1), 4, 4)


# A fixed global view in PlateCarree degrees. Computing the polygon full extent
# inside a timed section would build the whole polygon table and pollute point
# timings, so every benchmark draws at this constant extent instead.
_BIG_VIEW = ((-180.0, 180.0), (-90.0, 90.0))


def _shade(frame, mode, name):
    x_range, y_range = _BIG_VIEW
    return aggregate_and_shade(
        frame, mode, name, "viridis", x_range, y_range, _BIG_WIDTH, _BIG_HEIGHT
    )


@pytest.fixture(scope="module")
def million_cell_dataset():
    from tests.data.grids import make_global_dataset

    return make_global_dataset(_BIG_STEP_DEG)


@pytest.mark.slow
def test_switch_to_points_within_2s(million_cell_dataset):
    """SC-001: switching an open plot to points redraws within 2 s at ~1M cells."""
    ds_ = million_cell_dataset
    v = ds_.variables[0]
    step = ds_.time_steps[0]
    _warm_point_jit()

    def switch():
        centers = build_cell_centers(ds_, _BIG_PROJECTION)
        frame = build_point_frame(ds_, v, step, centers)
        return _shade(frame, RenderMode.POINTS, "v")

    _, elapsed = _timed(switch)
    print(f"\nswitch to points: {elapsed:.3f} s")
    assert elapsed <= 2.0


@pytest.mark.slow
def test_points_variable_change_at_most_half_polygon_time(million_cell_dataset):
    """SC-002: with cached centers, a point-mode variable change takes at most
    half the polygon-mode time for the same change."""
    ds_ = million_cell_dataset
    v, w = ds_.variables
    step = ds_.time_steps[0]
    _warm_point_jit()
    build_geodataframe(ds_, v, step, _BIG_PROJECTION)  # warm uxarray's grid cache
    centers = build_cell_centers(ds_, _BIG_PROJECTION)

    _, polygon_time = _timed(
        lambda: _shade(build_geodataframe(ds_, w, step, _BIG_PROJECTION),
                       RenderMode.POLYGONS, "w")
    )
    _, point_time = _timed(
        lambda: _shade(build_point_frame(ds_, w, step, centers), RenderMode.POINTS, "w")
    )
    print(f"\nvariable change: polygons {polygon_time:.3f} s, points {point_time:.3f} s")
    assert point_time <= 0.5 * polygon_time


@pytest.mark.slow
def test_points_reaggregation_not_slower_than_polygons(million_cell_dataset):
    """SC-003: zoom/pan re-aggregation in point mode is no slower than polygons."""
    ds_ = million_cell_dataset
    v = ds_.variables[0]
    step = ds_.time_steps[0]
    _warm_point_jit()
    polygons = build_geodataframe(ds_, v, step, _BIG_PROJECTION)
    points = build_point_frame(ds_, v, step, build_cell_centers(ds_, _BIG_PROJECTION))
    _shade(polygons, RenderMode.POLYGONS, "v")  # warm the polygon JIT too

    _, polygon_time = _timed(lambda: _shade(polygons, RenderMode.POLYGONS, "v"))
    _, point_time = _timed(lambda: _shade(points, RenderMode.POINTS, "v"))
    print(f"\nre-aggregate: polygons {polygon_time:.3f} s, points {point_time:.3f} s")
    assert point_time <= polygon_time


@pytest.mark.slow
def test_switch_back_to_polygons_not_slower_than_baseline():
    """SC-001, second half: switching back to polygons takes no longer than the
    pre-feature first polygon draw (tests/data/polygon_baseline_timings.json,
    written by tests/data/bench_render_modes.py), with a 20% noise margin.

    The baseline is valid only on the machine that produced it, and it includes
    datashader's compile cost. Run this test in its own process
    (`pytest -m slow -k switch_back`) so it pays the same cost. It builds its own
    dataset so uxarray's polygon cache is cold, as after opening in point mode.
    """
    import json

    from tests.data.bench_render_modes import BASELINE_JSON
    from tests.data.grids import make_global_dataset

    baseline = json.loads(BASELINE_JSON.read_text())[_BIG_PROJECTION]["polygons_first_draw"]
    ds_ = make_global_dataset(_BIG_STEP_DEG)
    v = ds_.variables[0]
    step = ds_.time_steps[0]
    build_cell_centers(ds_, _BIG_PROJECTION)  # the user was in point mode

    _, elapsed = _timed(
        lambda: _shade(build_geodataframe(ds_, v, step, _BIG_PROJECTION),
                       RenderMode.POLYGONS, "v")
    )
    print(f"\nswitch back to polygons: {elapsed:.3f} s (baseline {baseline:.3f} s)")
    assert elapsed <= 1.2 * baseline


@pytest.mark.slow
def test_first_plot_at_least_2x_sooner_when_starting_in_points(qtbot, monkeypatch):
    """SC-001 (feature 003): launching in Points shows the first plot at least 2x
    sooner than launching in Polygons, at ~1M cells.

    Each mode gets a *fresh* dataset: the module's shared `million_cell_dataset`
    has uxarray's polygon cache warmed by an earlier test, which would make the
    Polygons time artificially fast and order-dependent. This test doesn't
    pre-warm anything, as a real launch wouldn't. But when it runs after the other
    slow tests, datashader's JIT is already compiled, which shortens both timings
    (about 0.3 s vs 2.6 s, against 0.6 s vs 4.5 s when run alone). Points runs
    first, so any shared warm-up only helps Polygons, which keeps the 2x check
    conservative.
    """
    import uxview.main_window as main_window_module
    from tests.data.grids import make_global_dataset
    from uxview.main_window import MainWindow

    times = {}
    for mode in (RenderMode.POINTS, RenderMode.POLYGONS):
        dataset = make_global_dataset(_BIG_STEP_DEG)
        monkeypatch.setattr(main_window_module, "open_dataset", lambda paths, d=dataset: d)
        window = MainWindow(render_mode=mode)
        qtbot.addWidget(window)
        window.resize(900, 600)
        window.show()
        _, times[mode] = _timed(lambda w=window: w.open_paths(["x"]))

    print(
        f"\nfirst plot: points {times[RenderMode.POINTS]:.2f} s, "
        f"polygons {times[RenderMode.POLYGONS]:.2f} s"
    )
    assert times[RenderMode.POINTS] * 2 <= times[RenderMode.POLYGONS]


# -- Continent outlines (feature 004, T019) -------------------------------------


def _best_of(fn, repeats: int = 5) -> float:
    fn()  # warm-up: numba compile and caches
    return min(_timed(fn)[1] for _ in range(repeats))


@pytest.fixture(scope="module")
def million_cell_frames(million_cell_dataset):
    from uxview.render.points import build_cell_centers, build_point_frame
    from uxview.render.raster import build_geodataframe

    variable = million_cell_dataset.variables[0]
    step = million_cell_dataset.time_steps[0]
    centers = build_cell_centers(million_cell_dataset, _BIG_PROJECTION)
    return {
        RenderMode.POLYGONS: build_geodataframe(
            million_cell_dataset, variable, step, _BIG_PROJECTION
        ),
        RenderMode.POINTS: build_point_frame(million_cell_dataset, variable, step, centers),
    }


@pytest.mark.slow
@pytest.mark.parametrize("mode", [RenderMode.POLYGONS, RenderMode.POINTS])
@pytest.mark.parametrize("zoom", [1.0, 8.0])
def test_outlines_add_at_most_20_percent_or_25ms_to_a_redraw(million_cell_frames, mode, zoom):
    """SC-003 (amended): a pan/zoom redraw with outlines on takes at most 20% or
    25 ms longer than with them off, whichever is larger."""
    from uxview.render.outlines import project_outlines

    outlines = project_outlines(_BIG_PROJECTION)
    (x0, x1), (y0, y1) = _BIG_VIEW
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / (2 * zoom), (y1 - y0) / (2 * zoom)
    view = ((cx - hx, cx + hx), (cy - hy, cy + hy))
    frame = million_cell_frames[mode]

    def redraw(lines=None):
        return aggregate_and_shade(
            frame, mode, "v", "viridis", *view, _BIG_WIDTH, _BIG_HEIGHT, outlines=lines
        )

    off = _best_of(redraw)
    on = _best_of(lambda: redraw(outlines))
    print(f"\n{mode.value} zoom {zoom:g}x: off {off * 1000:.1f} ms, on {on * 1000:.1f} ms")
    assert on - off <= max(0.20 * off, 0.025)


@pytest.mark.slow
def test_toggling_outlines_redraws_within_half_a_second(qtbot, monkeypatch, million_cell_dataset):
    """SC-004: in Polygons mode (the slower one), at ~1M cells."""
    import uxview.main_window as main_window_module
    from uxview.main_window import MainWindow

    monkeypatch.setattr(main_window_module, "open_dataset", lambda paths: million_cell_dataset)
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(1000, 700)
    window.show()
    window.open_paths([])

    times = []
    for checked in (False, True, False, True):
        start = time.perf_counter()
        with qtbot.waitSignal(window._raster_engine.result_ready, timeout=10_000):
            window._outlines_action.setChecked(checked)
        times.append(time.perf_counter() - start)
    print(f"\ntoggle times: {', '.join(f'{t:.3f} s' for t in times)}")
    assert max(times) <= 0.5


@pytest.mark.slow
def test_projecting_outlines_cost_per_projection():
    """Extra main-thread work on a projection change (recorded, loosely bounded)."""
    from uxview.render.outlines import OutlineLevel, load_outlines, project_outlines
    from uxview.render.projection import COMMON_PROJECTIONS

    for level in OutlineLevel:
        load_outlines(level)
    costs = {
        name: _timed(lambda name=name: project_outlines(name))[1] for name in COMMON_PROJECTIONS
    }
    print("\nproject_outlines: " + ", ".join(f"{n} {t * 1000:.0f} ms" for n, t in costs.items()))
    assert max(costs.values()) < 0.5
