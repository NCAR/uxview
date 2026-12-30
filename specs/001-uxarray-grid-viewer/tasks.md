---

description: "Task list template for feature implementation"
---

# Tasks: UXarray Unstructured Grid Viewer

**Input**: Design documents from `/specs/001-uxarray-grid-viewer/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included — the constitution's Testing Standards principle (NON-NEGOTIABLE)
requires automated tests for every feature.

**Organization**: Tasks are grouped by user story to enable independent implementation
and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Single project, per plan.md: `src/uxview/`, `tests/` at repository root.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Create project skeleton directories per plan.md: `src/uxview/`,
      `src/uxview/data/`, `src/uxview/render/`,
      `src/uxview/widgets/`, `tests/unit/`, `tests/integration/`,
      `tests/contract/`, each with an `__init__.py` where applicable
- [X] T002 Create `pyproject.toml` declaring the project and its dependencies
      (uxarray, datashader, spatialpandas, xarray, numpy, Pillow, PySide6) and dev
      extras (pytest, pytest-qt, ruff, mypy)
- [X] T003 [P] Configure ruff in `pyproject.toml` (`[tool.ruff]`) per the
      constitution's Code Quality gate
- [X] T004 [P] Configure mypy in `pyproject.toml` (`[tool.mypy]`) and pytest
      (`[tool.pytest.ini_options]`, registering the `pytest-qt` plugin)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core data types and app scaffold that every user story builds on

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T005 [P] Define `Variable` and `TimeStep` dataclasses per data-model.md in
      `src/uxview/data/models.py`
- [X] T006 [P] Define `RasterRequest` and `RasterResult` dataclasses per
      data-model.md in `src/uxview/render/models.py`
- [X] T007 [P] Define `DatasetLoadError` exception and the `Dataset` dataclass shape
      (`source_paths`, `label`, `uxds`, `variables`, `time_steps`) in
      `src/uxview/data/dataset.py` (loading logic added in US1)
- [X] T008 [P] Implement `to_qimage()` (PIL image → `QImage`, no implicit scaling)
      per contracts/raster-engine.md in `src/uxview/render/qimage.py`
- [X] T009 Create `QApplication` bootstrap in `src/uxview/app.py` and the
      `python -m uxview` entry point in `src/uxview/__main__.py`
- [X] T010 Create an empty `MainWindow` shell (menu bar with an "Open" action
      placeholder, central layout reserving space for the plot view and selector
      widgets) in `src/uxview/main_window.py`

**Checkpoint**: Foundation ready - user story implementation can now begin

---

## Phase 3: User Story 1 - Open a dataset and view its default plot (Priority: P1) 🎯 MVP

**Goal**: Opening a valid unstructured-grid dataset immediately shows a rasterized
plot of a default variable at a default time step; invalid files produce a clear
error without disturbing any prior plot.

**Independent Test**: Open a known-good sample dataset and confirm a plot appears
without errors; open an invalid file and confirm a clear error message with no change
to any previously displayed plot.

### Tests for User Story 1 ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T011 [P] [US1] Unit tests for `open_dataset()` covering single-file and
      grid-file-plus-data-file(s) auto-detection (research.md §3) in
      `tests/unit/test_dataset.py`
- [X] T012 [P] [US1] Unit tests for `rasterize()` (`to_geodataframe()` →
      `datashader.Canvas.polygons()` → `shade()` → `QImage`) against a small
      synthetic unstructured-grid fixture in `tests/unit/test_raster.py`
- [X] T013 [P] [US1] Contract test: `open_dataset()` raises `DatasetLoadError` for
      an invalid file and does NOT raise for a valid dataset with a single variable
      or single time step, per contracts/dataset-loader.md in
      `tests/contract/test_dataset_loader_contract.py`
- [X] T014 [P] [US1] Contract test: `rasterize()` result's extent/pixel dimensions
      match the request, and it returns a blank `RasterResult` (never raises) for
      an out-of-range/empty view, per contracts/raster-engine.md in
      `tests/contract/test_raster_engine_contract.py`
- [X] T015 [P] [US1] Integration test (pytest-qt): opening a valid dataset shows the
      default plot; opening a second valid dataset replaces it; opening an invalid
      file shows an error and leaves the prior plot unchanged in
      `tests/integration/test_main_window.py`

### Implementation for User Story 1

- [X] T016 [US1] Implement `open_dataset(paths)` in
      `src/uxview/data/dataset.py`: auto-detect single vs. grid+data
      file(s) (research.md §3), call `uxarray.open_dataset`, discover face-centered
      plottable variables and time steps, wrap failures as `DatasetLoadError`
      (depends on T007)
- [X] T017 [US1] Implement `rasterize(request)` in
      `src/uxview/render/raster.py` per contracts/raster-engine.md
      (depends on T006, T008)
- [X] T018 [US1] Implement the initial `PlotView` (`QGraphicsView` +
      `QGraphicsPixmapItem` displaying a `QImage`, no zoom/pan yet) in
      `src/uxview/widgets/plot_view.py` (depends on T010)
- [X] T019 [US1] Wire the "Open" action in `src/uxview/main_window.py`:
      file dialog → `open_dataset()` → default variable/time step (first of each,
      per spec Assumptions) → full-extent `RasterRequest` → `rasterize()` → display
      via `PlotView`; on `DatasetLoadError`, show an error message and keep the
      previously displayed plot (FR-008) (depends on T016, T017, T018)

**Checkpoint**: At this point, User Story 1 should be fully functional and testable
independently

---

## Phase 4: User Story 2 - Select which variable and time step to display (Priority: P1)

**Goal**: Widgets let the researcher choose a variable and time step from the loaded
dataset; the plot updates to exactly that combination.

**Independent Test**: Load a dataset with multiple variables and time steps, select a
different variable and/or time step via the widgets, and confirm the plot updates
accordingly; load a single-time-step dataset and confirm the time-step widget
reflects that clearly.

### Tests for User Story 2 ⚠️

- [X] T020 [P] [US2] Unit tests for variable/time-step selector widgets populating
      from `Dataset.variables`/`Dataset.time_steps`, including the single-time-step
      case (Acceptance Scenario, User Story 2 #3), in `tests/unit/test_selectors.py`
- [X] T021 [US2] Integration test (pytest-qt): selecting a different variable and/or
      time step updates the plot to the new combination while leaving the other
      selection unchanged, added to `tests/integration/test_main_window.py`

### Implementation for User Story 2

- [X] T022 [P] [US2] Implement `VariableSelector` widget (populates from
      `Dataset.variables`, emits a selection-changed signal) in
      `src/uxview/widgets/variable_selector.py`
- [X] T023 [P] [US2] Implement `TimeStepSelector` widget (populates from
      `Dataset.time_steps`, clearly represents the single-time-step case) in
      `src/uxview/widgets/timestep_selector.py`
- [X] T024 [US2] Wire both selectors into `main_window.py`: on change, build a new
      `RasterRequest` reusing the current view extent, call `rasterize()`, and
      update `PlotView` (FR-005, FR-007) (depends on T022, T023, T017)
- [X] T025 [US2] Add a status indicator showing the currently displayed variable and
      time step (FR-010) in `main_window.py` (depends on T024)

**Checkpoint**: At this point, User Stories 1 AND 2 should both work independently

---

## Phase 5: User Story 3 - Zoom into the plot with the mouse (Priority: P2)

**Goal**: The researcher can zoom (and pan) the displayed plot with the mouse, and
each interaction re-aggregates the data at the new extent rather than stretching a
fixed-resolution image.

**Independent Test**: Load any dataset, produce a plot, zoom in and out with the
mouse, and confirm the displayed extent and rendered detail change accordingly.

### Tests for User Story 3 ⚠️

- [X] T026 [P] [US3] Unit test for the cursor-centered zoom calculation (the
      data-space point under the cursor stays under the cursor after zooming) in
      `tests/unit/test_plot_view_zoom.py`
- [X] T027 [US3] Integration test (pytest-qt): wheel-zooming redraws at the new
      extent with more detail, zooming back out returns toward the full extent, and
      the zoomed extent is preserved across a variable/time-step change (FR-007),
      added to `tests/integration/test_main_window.py`

### Implementation for User Story 3

- [X] T028 [US3] Implement cursor-centered wheel zoom and click-drag pan in
      `src/uxview/widgets/plot_view.py`, emitting a `viewport_changed`
      signal per contracts/plot-view-widget.md (depends on T018)
- [X] T029 [US3] Add a background `QThreadPool` worker for `rasterize()` calls
      triggered by `viewport_changed`, with a stale-result guard so a superseded
      in-flight aggregation never overwrites a newer one, in
      `src/uxview/render/raster.py` / `plot_view.py` (depends on T017, T028)
- [X] T030 [US3] Wire `viewport_changed` in `main_window.py` to rebuild the
      `RasterRequest` (current variable/time step, new extent) via the background
      worker (depends on T029, T024)

**Checkpoint**: All user stories should now be independently functional

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [X] T031 [P] Add a timing test asserting `rasterize()` meets the SC-001/SC-002/
      research.md §4 performance targets on a representative dataset, in
      `tests/unit/test_raster_benchmark.py` (constitution Performance Requirements)
- [X] T032 [P] Add the `uxview` console-script entry point to
      `pyproject.toml`
- [X] T033 Run ruff and mypy across `src/` and `tests/` and fix any violations
      (constitution Code Quality gate)
- [X] T034 Manually execute quickstart.md's validation steps end-to-end and record
      the outcome (constitution UX Consistency gate, applied to the running desktop
      app per plan.md's Constitution Check note)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Foundational phase completion
  - US1 and US2 are both Priority P1; US2's widgets are independent of US1's
    dataset-loading/rasterization work but both depend on the Phase 2 foundation
  - US3 (P2) builds on `PlotView` from US1 (T018) and the selector wiring from US2
    (T024) for its integration test, but its core zoom/pan mechanics (T028) only
    depend on US1's `PlotView`
- **Polish (Phase 6)**: Depends on all three user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) - no dependencies on
  other stories
- **User Story 2 (P1)**: Can start after Foundational (Phase 2); its widgets (T022,
  T023) are independent of US1, but wiring them (T024) needs `rasterize()` (T017)
  from US1
- **User Story 3 (P2)**: Can start after Foundational (Phase 2) for its zoom
  mechanics (needs `PlotView` from US1, T018); full integration (T030) needs US2's
  selector wiring (T024)

### Within Each User Story

- Tests MUST be written and FAIL before implementation
- Models/dataclasses before services/pipelines
- Rendering pipeline before UI wiring
- Story complete and independently testable before moving to the next priority

### Parallel Opportunities

- T003, T004 (Setup) can run in parallel
- T005, T006, T007, T008 (Foundational dataclasses/utilities, different files) can
  run in parallel
- All US1 test tasks (T011-T015, different files) can run in parallel
- T022, T023 (US2 widgets, different files) can run in parallel
- T031, T032 (Polish, different files) can run in parallel

---

## Parallel Example: User Story 1

```bash
# Launch all tests for User Story 1 together:
Task: "Unit tests for open_dataset() in tests/unit/test_dataset.py"
Task: "Unit tests for rasterize() in tests/unit/test_raster.py"
Task: "Contract test for dataset loader errors in tests/contract/test_dataset_loader_contract.py"
Task: "Contract test for raster engine result extent in tests/contract/test_raster_engine_contract.py"
Task: "Integration test for open/replace/error flows in tests/integration/test_main_window.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Open a sample dataset and confirm the default plot appears
   (quickstart.md, User Story 1 section)
5. Demo if ready

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add User Story 1 → validate independently → demo (MVP!)
3. Add User Story 2 → validate independently → demo
4. Add User Story 3 → validate independently → demo
5. Each story adds value without breaking previous stories

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Verify tests fail before implementing
- Commit after each task or logical group
- Stop at any checkpoint to validate a story independently
