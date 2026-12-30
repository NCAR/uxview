# Benchmarks: Point Rendering Mode

Machine: macOS, Apple Silicon (arm64). Libraries: datashader 0.19.1, numba 0.66.0,
matplotlib 3.10.9, uxarray 2026.7.0.

Grid: global 0.25° lon/lat, 1,036,800 cells (`tests/data/grids.py`). Image size: 1000×600.
Script: `python -m tests.data.bench_render_modes`. Each projection is timed in a fresh
process, so every first draw includes datashader's one-time compile cost.

What each column times:
- **First draw**: what opening a dataset or changing projection costs. In polygon mode that is
  `full_extent` (a cold polygon build) + `build_geodataframe` + aggregate. In point mode it is
  `build_cell_centers` + `build_point_frame` + aggregate.
- **Variable change**: switching from `v` to `w` with caches warm.
- **Re-aggregate**: one redraw of an already-built frame, which is what every zoom or pan does.

## Before (pre-feature commit 2e10a8b, polygons only)

Recorded in a separate git worktree of the pre-feature commit, so this is the original code.

| Projection | Polygons: first draw | Polygons: variable change | Polygons: re-aggregate |
|---|---|---|---|
| PlateCarree | 3.588 s | 1.118 s | 0.453 s |
| Robinson | 3.725 s | 1.084 s | 0.349 s |
| Orthographic | 3.519 s | 0.942 s | 0.218 s |

The first-draw times are stored in `tests/data/polygon_baseline_timings.json` for the SC-001
switch-back test.

An earlier "Before" run started its timer after `full_extent()` had already warmed uxarray's
polygon cache, so it under-reported the first draw (about 1.5–1.8 s). That run was discarded and
the script fixed.

## After (this feature)

| Projection | Polygons: first draw | Polygons: variable change | Polygons: re-aggregate | Points: first draw | Points: variable change | Points: re-aggregate |
|---|---|---|---|---|---|---|
| PlateCarree | 3.841 s | 1.206 s | 0.505 s | 0.472 s | 0.195 s | 0.016 s |
| Robinson | 3.885 s | 1.232 s | 0.512 s | 0.554 s | 0.226 s | 0.018 s |
| Orthographic | 3.550 s | 0.972 s | 0.252 s | 0.474 s | 0.178 s | 0.012 s |

**Polygon mode** is 1–15% slower in this run than in the "Before" run. The polygon code path
is unchanged apart from one render-mode check, and its output is byte-identical (SC-004). Two
pre-feature runs of the same script differed by up to 5%, and re-aggregation, the step most
affected here, varies the most between runs. This has not been isolated further. If it
matters, rerun both on an idle machine.

## Against the success criteria

| Criterion | Target | Measured (PlateCarree) | Result |
|---|---|---|---|
| SC-001 switch to points | ≤ 2 s | 0.47 s | ✅ |
| SC-001 switch back to polygons | ≤ pre-feature first draw (1.2× margin) | 3.74 s vs 3.59 s | ✅ (within margin; not faster) |
| SC-002 variable change | points ≤ 0.5 × polygons | 0.19 s vs 1.73 s (0.11×) | ✅ |
| SC-003 zoom/pan | points ≤ polygons | 0.014 s vs 0.46 s | ✅ |

The SC rows come from `pytest -m slow tests/unit/test_raster_benchmark.py -s`, which draws at
a fixed global view.

## Memory

Cached cell centers at 1,036,800 cells: a 1-byte keep mask per cell (about 1.0 MB) plus two
float64 arrays over the kept cells (about 16.6 MB), about 17.6 MB in total. Each point frame
also holds x, y and the values (about 20 MB at float64/float32). One frame is kept at a time
and it replaces the polygon frame while in point mode.

## Manual verification

2026-12-30: the manual pass in [quickstart.md](./quickstart.md) (steps 1–6) was done by hand
in the running desktop app after #1 and the fixed colormap range fix (#3) were merged, and
**passed**. It covered point mode and the fixed colormap range. Per-step notes and the size
of the dataset used were not recorded.
