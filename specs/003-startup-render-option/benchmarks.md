# Benchmarks: Choose the Render Mode at Startup

**Machine**: Apple M2 Pro, Python 3.12.13, offscreen Qt.

**Dataset**: `tests.data.grids.make_global_dataset(0.25)`, 1,036,800 cells.

**Method**:
- The script (kept with the PR notes) times `MainWindow.open_paths()` to the first plot.
- Each mode runs in its own fresh process on a fresh dataset, so both are cold (no JIT or uxarray cache warmed), as at a real launch.
- Polygon geodataframe builds are counted by wrapping `uxview.main_window.build_geodataframe`.

## Before (`main` at `964493f`, no `--render` option)

| Measurement | Result |
|---|---|
| Launch with files, first plot (always Polygons) | 3.91 s, 1 polygon build |
| Points wanted at launch: not possible from the command line, so the user waits for the Polygons first plot, then switches | 3.91 s, plus the switch to points (0.47–0.51 s, feature 002) |
| Internal path the feature will use: mode set to Points before opening | 0.62 s, 0 polygon builds |
| `uxview --render pointz` | `error: unrecognized arguments: --render`, exit 2, **2.36 s** wall time (heavy imports load before parsing) |

## After (branch `003-startup-render-option`)

The script now uses `MainWindow(render_mode=...)`, the path `uxview --render` takes. These runs overlapped with a `pytest -m slow` run on the same machine, so they may read slightly high.

| Measurement | Before | After |
|---|---|---|
| `uxview --render points` with files, first plot | not possible; 3.91 s Polygons first plot, then switch | **0.67 s**, 0 polygon builds |
| `uxview --render polygons` (or no option), first plot | 3.91 s | 4.11 s, 1 polygon build (unchanged path; within run-to-run variation) |
| Points vs Polygons to first plot | — | **6.1×** sooner (spec SC-001: ≥ 2×) |
| `uxview --render pointz` | 2.36 s, `unrecognized arguments` | **0.03–0.05 s**, `invalid choice: 'pointz' (choose from points, polygons)`, exit 2 |

The in-suite benchmark `test_first_plot_at_least_2x_sooner_when_starting_in_points` measured 0.60 s against 4.49 s (7.5×).

**Memory**: starting in Points builds no polygon geodataframe. It holds only the cell centers (about 17.6 MB at 1M cells, feature 002), so startup memory goes down. The Polygons path is unchanged.

## Manual verification

2026-12-31: the manual pass in [quickstart.md](./quickstart.md) (steps 1–7, including the speed check) was done by hand in the running desktop app and **passed**. Per-step notes were not recorded.
