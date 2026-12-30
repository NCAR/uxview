# Implementation Plan: UXarray Unstructured Grid Viewer

**Branch**: `001-uxarray-grid-viewer` | **Date**: 2026-07-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-uxarray-grid-viewer/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

A native desktop GUI application that opens unstructured-grid datasets via UXarray and
displays a rasterized plot of one selected variable at one selected time step, with
mouse-driven zoom. Rasterization uses UXarray's `to_geodataframe()` output fed directly
into `datashader.Canvas.polygons()` (bypassing HoloViews' browser-oriented interactive
layer) to produce a shaded image, which is converted to a `QImage` and displayed in a
PySide6 `QGraphicsView`. Every pan/zoom re-runs the datashader aggregation at the new
extent and pixel resolution so detail stays sharp regardless of zoom level, which is the
reason datashader was chosen over a plain matplotlib/Cartopy render for this feature.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: uxarray, datashader, spatialpandas, xarray, numpy, Pillow,
PySide6

**Storage**: N/A — reads local unstructured-grid dataset files (UGRID/MPAS/ICON/SCRIP/
Exodus, per UXarray's supported conventions) from disk; no application-managed
persistent storage in this feature

**Testing**: pytest, pytest-qt (for widget/interaction tests), pytest-benchmark-style
timing assertions for the rasterization pipeline

**Target Platform**: Cross-platform desktop (Windows, macOS, Linux) via Qt/PySide6;
native windowed app, no browser or web server involved

**Project Type**: Single desktop-app project

**Performance Goals**: Initial dataset open-to-plot ≤ 10s for typical dataset sizes
(SC-001); variable/time-step switch ≤ 3s (SC-002); pan/zoom re-aggregation should
complete well under 1s for typical dataset sizes so interaction feels continuous, per
the constitution's Performance Requirements principle

**Constraints**: Single-process desktop app; rasterization must scale to unstructured
grids with millions of faces without materializing a full-resolution vector render —
datashader aggregates directly to the on-screen pixel grid so memory is bounded by
widget resolution, not grid size; must run fully offline (no network dependency)

**Scale/Scope**: MVP scope is exactly the three user stories in the spec (open +
default plot, variable/time-step selection, mouse zoom); target datasets range from
small test grids up to multi-million-face unstructured meshes (e.g., MPAS, ICON)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Code Quality** — PASS (planned). Ruff (lint) and mypy (type-checking) run in CI;
  zero-error gate before merge, matching Quality Gates.
- **II. Testing Standards (NON-NEGOTIABLE)** — PASS (planned). pytest suite with unit
  tests (rasterization pipeline, dataset loading) and pytest-qt integration tests
  (widget wiring, zoom interaction) covering golden path + edge cases from the spec;
  CI blocks merge on red suite.
- **III. User Experience Consistency** — PASS (planned), with one interpretation note:
  the constitution's Quality Gates describe manual verification "in a running browser."
  This feature is an explicitly native desktop app with no browser involved; the
  equivalent verification step is a manual pass in the running desktop application
  instance, covering the golden path and at least one edge case, which this plan adopts
  as the operative gate. (Non-blocking; worth a future constitution wording amendment.)
- **IV. Performance Requirements** — PASS (planned). The rasterization pipeline
  (dataset → GeoDataFrame → datashader aggregation → shaded image) is exactly the
  kind of data-loading/rendering-pipeline change the constitution requires to be
  profiled/benchmarked before merge; Phase 1 contracts define the interface this
  benchmarking targets.

No constitution violations requiring justification; Complexity Tracking table is not
applicable for this plan.

## Project Structure

### Documentation (this feature)

```text
specs/001-uxarray-grid-viewer/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
src/
└── uxview/
    ├── __init__.py
    ├── __main__.py            # `python -m uxview` entry point
    ├── app.py                 # QApplication bootstrap
    ├── main_window.py         # QMainWindow: menu/toolbar, wires widgets together
    ├── data/
    │   ├── __init__.py
    │   └── dataset.py         # open_dataset(paths) -> Dataset; variable/time-step listing
    ├── render/
    │   ├── __init__.py
    │   ├── raster.py          # Dataset+selection+extent -> shaded datashader image
    │   └── qimage.py          # PIL/numpy image -> QImage conversion
    └── widgets/
        ├── __init__.py
        ├── plot_view.py        # QGraphicsView subclass: displays QImage, handles wheel zoom
        ├── variable_selector.py # Variable-selection widget
        └── timestep_selector.py # Time-step-selection widget

tests/
├── unit/
│   ├── test_dataset.py
│   └── test_raster.py
├── integration/
│   └── test_main_window.py    # pytest-qt: open dataset, switch variable/time step, zoom
└── contract/
    ├── test_dataset_loader_contract.py
    └── test_raster_engine_contract.py
```

**Structure Decision**: Single Python desktop-app project under `src/uxview/`,
following the constitution's Code Quality principle (small, single-purpose modules:
data loading, rasterization, image conversion, and widgets are each isolated so they
can be tested independently per the Testing Standards principle). No `backend/`/
`frontend/` split applies — there is no client/server boundary in a native desktop app.

## Complexity Tracking

No constitution violations were identified; this section is not applicable.
