# Benchmarks: Continent Outlines Overlay

Machine: the project owner's arm64 Mac. Command: `python -m tests.data.bench_outlines`.

Setup:
- `make_global_dataset(0.25)`, 1,036,800 cells, 1000×600.
- Redraws are best of 5 after a warm-up.
- "Projection change" is a single cold run (full extent + polygon build + first draw).

## Before (T001): commit `4975280`, unchanged code

| Measurement | PlateCarree | Robinson | Orthographic |
|---|---|---|---|
| projection_change | 3.72 s | 2.43 s | 2.00 s |
| polygons_full_off | 460.4 ms | 471.1 ms | 247.7 ms |
| polygons_zoom8_off | 409.9 ms | 413.8 ms | 222.5 ms |
| points_full_off | 14.2 ms | 14.3 ms | 14.5 ms |
| points_zoom8_off | 12.6 ms | 12.6 ms | 10.6 ms |

## After (T021): branch `004-continent-outlines`, outlines drawn with PIL

| Measurement | PlateCarree | Robinson | Orthographic |
|---|---|---|---|
| projection_change (outlines off) | 3.75 s | 2.45 s | 2.08 s |
| project_outlines (added to a projection change with outlines on) | 63.0 ms | 38.3 ms | 34.5 ms |
| polygons_full_off | 450.3 ms | 468.2 ms | 242.4 ms |
| polygons_full_on | 453.8 ms | 472.1 ms | 247.9 ms |
| polygons_zoom8_off | 408.8 ms | 408.8 ms | 212.7 ms |
| polygons_zoom8_on | 410.2 ms | 411.4 ms | 214.7 ms |
| points_full_off | 14.0 ms | 13.6 ms | 12.9 ms |
| points_full_on | 15.6 ms | 14.7 ms | 14.5 ms |
| points_zoom8_off | 12.3 ms | 12.3 ms | 12.1 ms |
| points_zoom8_on | 14.5 ms | 14.1 ms | 13.6 ms |

The "off" path runs exactly the pre-feature code. Its differences from the "before" table
(−3% to +2%) are run-to-run noise.

## Results against the success criteria

| Criterion | Target | Measured | Result |
|---|---|---|---|
| SC-003 (amended) pan/zoom redraw, outlines on vs off | ≤ 20% or ≤ 25 ms longer, whichever is larger | Polygons +1.4 to +5.5 ms (≤ 2.3%); Points +1.1 to +2.2 ms (8–18%) | ✅ Also within the original 20% limit |
| SC-004 toggle, Polygons, ~1M cells | ≤ 0.5 s | 0.473–0.483 s (`pytest -m slow`, 4 toggles) | ✅ but with a thin margin: the toggle is one polygon redraw |
| Feature 003 SC-001 (first plot in Points ≥ 2× sooner) | must not regress | 0.33 s vs 2.50 s in Polygons (in the slow suite) | ✅ (it regressed to 2.37 s with the first, datashader-based drawing; see research.md §4) |
| Projection change | about 0.1 s extra (plan) | 30–75 ms for `project_outlines` across all 7 projections | ✅ |
| Memory | about 4.5 MB per projection (plan) | Not measured separately; both projected levels for the current projection only | — |

`DETAIL_ZOOM` = 2.0, kept after the manual pass (T024).

## Offline check (T022)

Done on 2026-12-31 as a simulated first run, without touching the real cartopy cache:
- cartopy's `data_dir` and `pre_existing_data_dir` pointed at a new empty folder;
- `socket.socket.connect` and `socket.create_connection` patched to raise;
- `MainWindow` (offscreen) opened the 5° global test grid.

Result:
- the plot had **11,098 outline pixels**;
- the empty cartopy folder was still empty afterwards, so nothing was downloaded.

`tests/unit/test_outlines.py::test_load_outlines_needs_no_download_or_network` guards the
same thing in CI.

The real-machine version (Wi-Fi off, or a machine that has never run cartopy;
quickstart.md §2) is part of the manual pass.

## Wheel contents (T023)

`pip wheel . --no-deps` contains:
- `uxview/resources/outlines/coarse.parquet` (133 KB);
- `uxview/resources/outlines/detailed.parquet` (2.79 MB);
- `uxview/resources/outlines/README.md`;
- `uxview/render/outlines.py`.

## Manual pass (T024)

Done by the project owner on 2026-12-31: quickstart.md §3 (12 steps) and the §2 offline
check, in the running app. **All passed.** `DETAIL_ZOOM` stays at 2.0.

**Toggle speed (SC-004)**: the project owner decided not to add the faster toggle (reuse the
last data image and only add or remove the line layer). The toggle stays one polygon
redraw, 0.473–0.483 s, within the 0.5 s target.
