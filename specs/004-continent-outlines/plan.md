# Implementation Plan: Continent Outlines Overlay

**Branch**: `004-continent-outlines` | **Date**: 2026-12-31 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/004-continent-outlines/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Draw Natural Earth coastlines and land borders between countries as thin black lines over the
data. A new **Overlays → Continental Boundaries** menu item, checked at every start, turns them
on and off.

**Data**:
- Two detail levels ship inside the package as GeoParquet files, prepared with GeoPandas:
  - coarse: 1:110M, 0.12 MB;
  - detailed: 1:10M simplified to 0.005°, 2.7 MB.
- No download is ever needed (research.md §1–2).

**Projection**: the lines are projected on the main thread, once per projection, with the same
cartopy `transform_points` call UXarray uses for the data. Points off the globe split the lines,
which handles Orthographic's far side. This takes 60–90 ms instead of 3–6 s for cartopy's
per-geometry method (research.md §3).

**Drawing**:
- `aggregate_and_shade()` draws the lines with PIL on a transparent layer, pixel-aligned with
  the datashader canvas, and composites it over the data. So it runs in the existing
  background `RasterEngine` for pan and zoom.
  - *Revised during implementation*: the original design used datashader's `Canvas.line`.
    That cost 1.8 s of numba compile on the first plot and broke feature 003's
    first-plot target. See research.md §4.
- With outlines off, the drawing code is skipped and the output is pixel-identical to today
  (research.md §4).
- The detail level is picked for each redraw: detailed at 2× zoom and beyond (research.md §5).

**SC-003 amended (2026-12-31)**: a Points-mode redraw at 1M cells takes only 14 ms, and the
outlines add about 10–21 ms to it, which would break a pure "≤ 20% slower" limit. The project
owner approved the amendment: "≤ 20% **or** ≤ 25 ms longer, whichever is larger". Polygons mode
meets the 20% part easily (about 2–5%) (research.md §6).

## Technical Context

**Language/Version**: Python 3.12+

**Primary Dependencies**:
- Existing: GeoPandas (data preparation and loading, as the user chose), shapely, cartopy
  (projection only), datashader (data only), PIL (outline drawing), PySide6.
- New direct dependency: `pyarrow>=14`. It is already installed through spatialpandas;
  declaring it covers `geopandas.read_parquet`.

**Storage**:
- Two bundled read-only GeoParquet resources under `src/uxview/resources/outlines/`,
  declared as setuptools package data.
- No user settings are saved (FR-003).

**Testing**: pytest and pytest-qt.
- Unit tests:
  - loading, projection invariants and level choice;
  - the offline guarantee;
  - pixels drawn and left alone.
- Contract tests: the background engine carries outlines.
- Integration tests:
  - menu order, check state and keyboard access;
  - toggle keeps the extent and doesn't rebuild the frame;
  - the off state persists across changes.
- Slow benchmarks: redraw time on and off per mode, toggle time, projection-change cost.

**Target Platform**: cross-platform desktop through PySide6; CI on ubuntu-latest (offscreen).

**Project Type**: single desktop-app project (`src/uxview/`).

**Performance Goals**:
- SC-003: pan and zoom no more than 20% or 25 ms slower at 1M cells, whichever is larger.
- SC-004: toggle ≤ 0.5 s.
- Projection change: about 0.1 s extra.

**Constraints**:
- Must work offline (FR-009).
- cartopy/PROJ stays main-thread only.
- Pixel-identical output with outlines off (SC-006).
- Lines line up with the data (shared transform).

**Scale/Scope**:
- 3 user stories.
- 1 new module (`render/outlines.py`) and 2 resource files plus their README.
- 1 developer script.
- Edits to `render/raster.py`, `render/models.py`, `main_window.py`, `pyproject.toml`,
  `README.md`.
- Memory: about 4.5 MB of projected lines for the current projection only.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|---|---|---|
| I. Code Quality | One small module with a single purpose. One optional argument and one dataclass field added. No speculative "overlay framework": the menu holds one action, and a second overlay can generalize later. Must pass ruff and mypy with zero errors. | Pass |
| II. Testing Standards | Tests come first (TDD) for every FR and SC listed in contracts/overlays.md. Edge cases: no dataset, the 180° meridian, Orthographic's far side, offline, off-state persistence. Existing golden images are unchanged because `outlines=None` is the default. | Pass |
| III. UX Consistency | The menu follows the File menu's conventions: `&` access keys, standard check mark. Same line style in every view. The manual pass is in quickstart.md §3 (12 steps, including edge cases). Contrast: black lines, with the dark-colormap limitation accepted in the spec. | Pass (manual pass is a merge gate) |
| IV. Performance | Touches rendering, so the before/after benchmarks are required: redraw on/off per mode, toggle, projection change, at about 1M cells. Memory is stated (about 4.5 MB). Budget per the amended SC-003: Polygons about +2–5%; Points about +10–21 ms, inside the 25 ms allowance. | Pass |
| Quality gates / workflow | Work on branch `004-continent-outlines`; PR to the protected `main`; the `test` CI check is required. | Pass |

**Post-design re-check (after Phase 1)**: still passes.
- The new arguments and fields default to "no outlines", so existing callers, tests and
  goldens don't change.
- PROJ work is confined to `project_outlines()` on the main thread.
- The Points-mode overhead is covered by the amended SC-003. The slow benchmark checks it against the 25 ms allowance.

## Project Structure

### Documentation (this feature)

```text
specs/004-continent-outlines/
├── plan.md              # This file
├── research.md          # Phase 0: data source, bundling, projection, drawing, level switch, perf budget
├── data-model.md        # Phase 1: OutlineLevel, ProjectedOutlines, overlay state, model changes
├── quickstart.md        # Phase 1: automated checks, offline check, 12-step manual pass
├── contracts/
│   └── overlays.md      # Phase 1: menu UI, render.outlines API, aggregate_and_shade, ZoomRasterRequest
├── checklists/
│   └── requirements.md  # spec quality checklist
└── tasks.md             # Phase 2 (/speckit-tasks; not created here)
```

### Source Code (repository root)

```text
src/uxview/
├── main_window.py                  # &Overlays menu + checkable &Continental Boundaries; lazy ProjectedOutlines
│                                   #   cache per projection; pass outlines to aggregate_and_shade / ZoomRasterRequest;
│                                   #   toggle re-submits at the current extent
├── render/
│   ├── outlines.py                 # NEW: OutlineLevel, load_outlines, ProjectedOutlines, project_outlines, DETAIL_ZOOM
│   ├── raster.py                   # aggregate_and_shade(..., outlines=None): draw_outlines + alpha_composite; _RasterJob passes outlines
│   └── models.py                   # ZoomRasterRequest.outlines: ProjectedOutlines | None = None
└── resources/
    └── outlines/                   # NEW package data
        ├── coarse.parquet          # Natural Earth 1:110M coastline + land borders (lon/lat LineStrings)
        ├── detailed.parquet        # Natural Earth 1:10M, simplify(0.005°)
        └── README.md               # source, NE version, public-domain notice, regeneration command

scripts/
└── build_outlines.py               # NEW (developer-only): fetch NE via cartopy, merge/explode/simplify, write parquet

tests/
├── unit/
│   ├── test_outlines.py            # NEW: load, offline guarantee, projection invariants (all projections),
│   │                               #   Orthographic far side, transform alignment, for_view threshold
│   ├── test_raster.py              # extend: lines drawn black on top & over empty areas; outlines=None identical
│   └── test_raster_benchmark.py    # extend (slow): redraw on/off per mode, toggle, projection-change cost
├── contract/
│   └── test_raster_engine_contract.py  # extend: ZoomRasterRequest with outlines renders lines off the GUI thread
└── integration/
    └── test_main_window.py         # extend: menu order/check/keys, toggle keeps extent & frame, off persists,
                                    #   toggle with no dataset

pyproject.toml                      # + pyarrow>=14; [tool.setuptools.package-data] uxview = ["resources/outlines/*"]
README.md                           # Overlays menu and continent outlines (FR-012)
```

**Structure Decision**:
- The existing single-project layout.
- New code goes in `render/` next to the rest of the pipeline.
- The bundled data goes in a new `resources/` package-data directory. The existing
  `uxview/data/` package holds dataset-loading code, not static files, so the data doesn't
  go there.

## Complexity Tracking

| Deviation | Why | Resolution |
|---|---|---|
| Bundling about 2.9 MB of map data in the package | Needed for offline use (FR-009, SC-005). | Accepted: smallest format measured, simplified within the accuracy target. |
