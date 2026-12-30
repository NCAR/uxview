# Implementation Plan: Point Rendering Mode

**Branch**: `002-point-render-mode` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-point-render-mode/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Add a "Render: Polygons | Points" control. Polygon mode stays byte-for-byte unchanged.

Point mode works like this:
- It projects each grid's cell centers (`uxgrid.face_lon` / `face_lat`) once per
  (dataset, projection).
- It keeps exactly the cells polygon mode draws. It drops cells that cross the ±180° line,
  and cells with a corner that projects to NaN.
- It aggregates the cells with `datashader.Canvas.points(..., agg=ds.mean(var))` with no
  spreading, so each cell is one pixel.
- It reuses the existing shading, legend, QImage and background pan/zoom engine.

A prototype at about 1 million cells measured point mode at 4–20× faster than polygons for a
redraw and about 100× faster for pan/zoom re-aggregation (research.md §4). It also confirmed
that the point cell set is identical to polygon mode's for all 7 projections
(research.md §2).

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: The same as 001: uxarray, datashader, spatialpandas, cartopy,
pandas, numpy, matplotlib, Pillow and PySide6. **No new dependencies.**

**Storage**: N/A. The render mode lasts only for the session (spec Assumptions).

**Testing**: pytest, pytest-qt, and timing assertions in `tests/unit/test_raster_benchmark.py`

**Target Platform**: Cross-platform desktop (Windows, macOS, Linux) through PySide6

**Project Type**: Single desktop-app project (`src/uxview/`)

**Performance Goals**:
- SC-001: switching to points takes ≤ 2 s at 1 million cells.
- SC-002: a point-mode variable or time-step change takes ≤ 0.5× the polygon time at
  1 million cells or more.
- SC-003: point pan/zoom is no slower than polygon pan/zoom.

The prototype measured 0.1–1.2 s, 4–20×, and about 100× respectively.

**Constraints**:
- cartopy/PROJ calls happen on the main thread only (001 finding).
- Polygon output must be pixel-identical (SC-004).
- Point mode must show the same cells as polygon mode (FR-003).
- Points are exactly one pixel, with no spreading (Clarification Q1).

**Scale/Scope**:
- The two P1 user stories in the spec.
- Cell-centered variables only.
- Grids up to multi-million cells. The cached centers cost two float64 arrays plus one bool
  mask per cell, about 17 MB at 1 million cells. That is the memory cost the constitution's
  Performance principle asks the plan to state.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Code Quality**: PASS. The plan adds one small module (`render/points.py`) and one
  widget (`widgets/render_mode_selector.py`) that copies `ProjectionSelector`. The
  `geodataframe` → `frame` rename keeps names honest now that the field holds either
  kind of frame. ruff and mypy gates are unchanged.
- **II. Testing Standards**: PASS (planned). The plan adds:
  - contract tests for cell-set equality (every projection) and finite centers;
  - unit tests for one-pixel aggregation and for NaN and empty frames;
  - a polygon golden-image regression test (SC-004);
  - pytest-qt tests for mode persistence, extent preservation and status text;
  - benchmark tests.
- **III. UX Consistency**: PASS (planned). The selector copies the existing selector pattern
  and keyboard behavior. A manual pass in the running application (constitution
  v1.0.1) is defined in quickstart.md.
- **IV. Performance**: PASS (planned). The plan includes:
  - before/after benchmark numbers from `test_raster_benchmark.py`, for the PR description;
  - the stated memory cost of cached centers (above);
  - pan/zoom that gets faster in point mode, and an unchanged polygon path.

No violations. Complexity Tracking does not apply.

**Post-design re-check (after Phase 1)**: still PASS.
- The design adds no dependency, threading model or storage.
- The one reliance on uxarray behavior (`antimeridian_face_indices` computed relative to
  longitude 0) is guarded by a contract test for every registered projection
  (research.md §2).

## Project Structure

### Documentation (this feature)

```text
specs/002-point-render-mode/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   ├── raster-engine.md
│   └── render-mode-selector.md
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
src/uxview/
├── main_window.py                 # CHANGED: render-mode state, CellCenters cache, mode-change handler, status text
├── render/
│   ├── models.py                  # CHANGED: RenderMode enum + default; ZoomRasterRequest.frame/render_mode; RasterRequest.render_mode
│   ├── points.py                  # NEW: CellCenters, build_cell_centers(), build_point_frame()
│   └── raster.py                  # CHANGED: aggregate_and_shade() dispatches polygons/points; full_extent() and rasterize() take render_mode
└── widgets/
    └── render_mode_selector.py    # NEW: Polygons/Points combo box

tests/
├── contract/
│   └── test_raster_engine_contract.py   # CHANGED: cell-set equality + finite centers for every projection
├── unit/
│   ├── test_points.py                   # NEW: keep mask, point frame, one-pixel aggregation, NaN/empty frames
│   ├── test_raster.py                   # CHANGED: polygon golden-image regression (SC-004); point-mode full_extent
│   ├── test_raster_benchmark.py         # CHANGED: ~1M-cell polygon vs. point timings (SC-001..003)
│   └── test_selectors.py                # CHANGED: RenderModeSelector items/default/signal
├── integration/
│   └── test_main_window.py              # CHANGED: mode persistence, extent preservation, status text, pre-open selection
└── data/
    ├── __init__.py
    ├── grids.py                         # NEW: make_global_face_vertices(), make_global_dataset()
    ├── make_polygon_golden.py           # NEW: run once at the pre-feature commit (T001)
    ├── bench_render_modes.py            # NEW: before/after timings (T002, T019)
    ├── polygon_golden_PlateCarree.png   # NEW: SC-004 reference images
    ├── polygon_golden_Orthographic.png
    ├── polygon_golden_value_ranges.json # NEW: value ranges + library versions
    └── polygon_baseline_timings.json    # NEW: pre-feature first-draw times (SC-001 switch-back)
```

**Structure Decision**: Keep the existing single-project layout. Point-specific geometry
goes in its own `render/points.py`, so `raster.py` stays the place that only aggregates and
shades, and the 001 rule that the main thread does projection while the background does
aggregation is visible in the module boundaries.

## Complexity Tracking

No constitution violations were identified, so this section does not apply.
