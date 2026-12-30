"""Before/after render timings on a ~1M-cell global grid (tasks T002 and T019).

    python -m tests.data.bench_render_modes            # all projections, prints a table
    python -m tests.data.bench_render_modes --write-baseline   # + polygon_baseline_timings.json

Each projection is timed in a fresh subprocess, so every "first draw" includes
datashader's one-time numba compile cost, as a real projection change after app
start would. Point-mode timings are included once the point renderer exists.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

DATA_DIR = Path(__file__).parent
BASELINE_JSON = DATA_DIR / "polygon_baseline_timings.json"
PROJECTIONS = ("PlateCarree", "Robinson", "Orthographic")
STEP_DEG = 0.25
WIDTH, HEIGHT = 1000, 600


def _time(fn):
    start = time.perf_counter()
    value = fn()
    return value, time.perf_counter() - start


def measure(projection: str) -> dict[str, float]:
    from tests.data.grids import make_global_dataset
    from uxview.render import raster

    dataset = make_global_dataset(STEP_DEG)
    v, w = dataset.variables
    step = dataset.time_steps[0]
    # A fixed global view (no full_extent() inside timed sections: in POLYGONS
    # mode it builds the polygon table and would warm uxarray's cache).
    if projection == "PlateCarree":
        x_range, y_range = (-180.0, 180.0), (-90.0, 90.0)
    else:
        x_range, y_range = (-1.8e7, 1.8e7), (-9.0e6, 9.0e6)

    try:
        from uxview.render.models import RenderMode
        from uxview.render.points import build_cell_centers, build_point_frame
    except ImportError:  # pre-feature code: polygons only
        RenderMode = None

    def shade(frame, name, mode=None):
        args = (frame, mode, name) if mode is not None else (frame, name)
        return raster.aggregate_and_shade(*args, "viridis", x_range, y_range, WIDTH, HEIGHT)

    out: dict[str, float] = {}
    poly_mode = RenderMode.POLYGONS if RenderMode else None
    # First draw = what opening a dataset or changing projection did before this
    # feature: full_extent() (cold polygon build) + build_geodataframe + aggregate.
    _, t_extent = _time(lambda: raster.full_extent(dataset, projection))
    gdf, t_build = _time(lambda: raster.build_geodataframe(dataset, v, step, projection))
    _, t_agg = _time(lambda: shade(gdf, "v", poly_mode))
    out["polygons_first_draw"] = t_extent + t_build + t_agg
    gdf_w, t_build_w = _time(lambda: raster.build_geodataframe(dataset, w, step, projection))
    _, t_agg_w = _time(lambda: shade(gdf_w, "w", poly_mode))
    out["polygons_variable_change"] = t_build_w + t_agg_w
    _, out["polygons_reaggregate"] = _time(lambda: shade(gdf_w, "w", poly_mode))

    if RenderMode is not None:
        centers, t_centers = _time(lambda: build_cell_centers(dataset, projection))
        frame, t_frame = _time(lambda: build_point_frame(dataset, v, step, centers))
        _, t_pagg = _time(lambda: shade(frame, "v", RenderMode.POINTS))
        out["points_first_draw"] = t_centers + t_frame + t_pagg
        frame_w, t_frame_w = _time(lambda: build_point_frame(dataset, w, step, centers))
        _, t_pagg_w = _time(lambda: shade(frame_w, "w", RenderMode.POINTS))
        out["points_variable_change"] = t_frame_w + t_pagg_w
        _, out["points_reaggregate"] = _time(lambda: shade(frame_w, "w", RenderMode.POINTS))
    return out


def main() -> None:
    if len(sys.argv) > 2 and sys.argv[1] == "--child":
        print(json.dumps(measure(sys.argv[2])))
        return
    results = {}
    for projection in PROJECTIONS:
        proc = subprocess.run(
            [sys.executable, "-m", "tests.data.bench_render_modes", "--child", projection],
            capture_output=True, text=True, check=True,
        )
        results[projection] = json.loads(proc.stdout.strip().splitlines()[-1])
    keys = list(next(iter(results.values())))
    print("| Projection | " + " | ".join(keys) + " |")
    print("|---" * (len(keys) + 1) + "|")
    for projection, row in results.items():
        print(f"| {projection} | " + " | ".join(f"{row[k]:.3f} s" for k in keys) + " |")
    if "--write-baseline" in sys.argv:
        BASELINE_JSON.write_text(json.dumps(
            {p: {"polygons_first_draw": r["polygons_first_draw"]} for p, r in results.items()},
            indent=2) + "\n")
        print(f"wrote {BASELINE_JSON.name}")


if __name__ == "__main__":
    main()
