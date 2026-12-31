"""Redraw and projection-change timings with continent outlines off and on, on a
~1M-cell global grid (feature 004, tasks T001 and T021).

    python -m tests.data.bench_outlines

Prints a markdown table for specs/004-continent-outlines/benchmarks.md. Each
redraw is the best of 5 after a warm-up. "Outlines on" columns appear once
`uxview.render.outlines` exists; before that, only the "off" (baseline) numbers
are measured.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

PROJECTIONS = ("PlateCarree", "Robinson", "Orthographic")
STEP_DEG = 0.25
WIDTH, HEIGHT = 1000, 600
ZOOM = 8.0
REPEATS = 5


def best_of(fn: Callable[[], Any], repeats: int = REPEATS) -> float:
    fn()  # warm-up (numba compile, caches)
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        times.append(time.perf_counter() - start)
    return min(times)


def once(fn: Callable[[], Any]) -> tuple[Any, float]:
    start = time.perf_counter()
    value = fn()
    return value, time.perf_counter() - start


def _zoomed(extent, factor):
    (x0, x1), (y0, y1) = extent
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / (2 * factor), (y1 - y0) / (2 * factor)
    return (cx - hx, cx + hx), (cy - hy, cy + hy)


def measure(dataset, projection: str) -> dict[str, float]:
    from uxview.render.models import RenderMode
    from uxview.render.points import build_cell_centers, build_point_frame
    from uxview.render.raster import aggregate_and_shade, build_geodataframe, full_extent
    from uxview.widgets.plot_view import fit_aspect_ratio

    try:
        from uxview.render.outlines import project_outlines
    except ImportError:  # before feature 004
        project_outlines = None

    v = dataset.variables[0]
    step = dataset.time_steps[0]
    out: dict[str, float] = {}

    # Projection change in Polygons mode: full extent + frame build + first draw.
    extent, t_extent = once(lambda: full_extent(dataset, projection))
    frame, t_build = once(lambda: build_geodataframe(dataset, v, step, projection))
    full = fit_aspect_ratio(*extent, WIDTH, HEIGHT)
    polygons = RenderMode.POLYGONS
    _, t_draw = once(
        lambda: aggregate_and_shade(frame, polygons, "v", "viridis", *full, WIDTH, HEIGHT)
    )
    out["projection_change"] = t_extent + t_build + t_draw
    if project_outlines is not None:
        _, out["project_outlines"] = once(lambda: project_outlines(projection))

    centers = build_cell_centers(dataset, projection)
    frames = {
        RenderMode.POLYGONS: frame,
        RenderMode.POINTS: build_point_frame(dataset, v, step, centers),
    }
    outlines = project_outlines(projection) if project_outlines is not None else None
    views = {"full": full, "zoom8": _zoomed(full, ZOOM)}
    for mode, mode_frame in frames.items():
        for view_name, (x_range, y_range) in views.items():
            def draw(lines=None, mode=mode, mode_frame=mode_frame, x=x_range, y=y_range):
                kwargs = {} if lines is None else {"outlines": lines}
                return aggregate_and_shade(
                    mode_frame, mode, "v", "viridis", x, y, WIDTH, HEIGHT, **kwargs
                )

            key = f"{mode.value.lower()}_{view_name}"
            out[f"{key}_off"] = best_of(draw)
            if outlines is not None:
                out[f"{key}_on"] = best_of(lambda draw=draw: draw(outlines))
    return out


def main() -> None:
    from tests.data.grids import make_global_dataset

    dataset = make_global_dataset(STEP_DEG)
    print(f"{dataset.uxds.uxgrid.n_face} cells, {WIDTH}x{HEIGHT}, best of {REPEATS}\n")
    results = {p: measure(dataset, p) for p in PROJECTIONS}
    keys = list(next(iter(results.values())))
    print("| Measurement | " + " | ".join(PROJECTIONS) + " |")
    print("|---" * (len(PROJECTIONS) + 1) + "|")
    for key in keys:
        cells = []
        for p in PROJECTIONS:
            value = results[p][key]
            cells.append(f"{value * 1000:.1f} ms" if value < 1 else f"{value:.2f} s")
        print(f"| {key} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
