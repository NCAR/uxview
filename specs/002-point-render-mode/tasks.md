# Tasks: Point Rendering Mode

**Input**: Design documents from `/specs/002-point-render-mode/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/raster-engine.md, contracts/render-mode-selector.md, quickstart.md

**Tests**: Included. The constitution's Testing Standards principle is NON-NEGOTIABLE: every feature ships with automated tests for the golden path and the edge cases.

**Organization**: Tasks are grouped by user story, so each story can be implemented and tested on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2)
- Paths are relative to the repository root. Source lives in `src/uxview/`, tests in `tests/`.

---

## Phase 1: Setup (capture the "before" state)

**Purpose**: Record polygon mode's current output and speed **before any source file
changes**. SC-004 (polygon output pixel-identical) and the constitution's before/after
benchmark rule both need these.

- [X] T001 Create the shared grid helpers, then `tests/data/make_polygon_golden.py`, a script run from the repo root.
  - Create an empty `tests/data/__init__.py` (so `tests.data.grids` imports like the other test packages) and `tests/data/grids.py` with two functions:
    - `make_global_face_vertices(step_deg: float) -> np.ndarray` returns an (n_face, 4, 2) array of lon/lat quads covering -180..180 × -90..90.
    - `make_global_dataset(step_deg) -> Dataset` builds that grid with `ux.Grid.from_face_vertices(..., latlon=True)`, adds two float32 variables, `v` (the cell index) and `w` (`n_face - 1 - index`), and wraps it in a `uxview.data.dataset.Dataset` with no time dimension.
  - In the script, use `make_global_dataset(5.0)` (72×36 = 2,592 cells).
  - Call the **current** `uxview.render.raster.rasterize()` for projections `PlateCarree` and `Orthographic`, at `full_extent(...)`, 200×100 pixels, colormap `viridis`.
  - Save each `RasterResult.image` as a PNG: `tests/data/polygon_golden_PlateCarree.png` and `tests/data/polygon_golden_Orthographic.png`.
  - Also write `tests/data/polygon_golden_value_ranges.json` containing each projection's `value_range` and an `"environment"` object with `datashader.__version__`, `numba.__version__`, `matplotlib.__version__` and `platform.machine()`.
  - Run it once and commit the outputs. **This must run before T003 modifies any `src/` file.**
- [X] T002 Record baseline polygon timings in `specs/002-point-render-mode/benchmarks.md`.
  - Use `make_global_face_vertices(0.25)` from `tests/data/grids.py` (1440×720 = 1,036,800 cells), as in research.md §4. This needs T001's `grids.py`.
  - Time the current polygon path for PlateCarree, Robinson and Orthographic, at 1000×600 pixels:
    - first draw: `build_geodataframe` + `aggregate_and_shade`;
    - a variable change from `v` to `w` with the grid geodataframe cache warm (build the 1M-cell dataset with the same two variables);
    - one re-aggregation, which stands in for a zoom.
  - Write the "Before" table. Also write the first-draw times per projection to `tests/data/polygon_baseline_timings.json` for T018. Keep the script at `tests/data/bench_render_modes.py` so T019 can rerun it.

---

## Phase 2: Foundational (blocking prerequisites)

**Purpose**: Shared model changes and fixtures that both user stories depend on. They change no behavior.

**⚠️ CRITICAL**: No user-story work can begin until this phase is complete.

- [X] T003 In `src/uxview/render/models.py`, make these changes:
  - Add `class RenderMode(str, Enum)` with `POLYGONS = "Polygons"` and `POINTS = "Points"`, plus `DEFAULT_RENDER_MODE = RenderMode.POLYGONS`.
  - In `ZoomRasterRequest`, rename `geodataframe: Any` to `frame: Any` and add `render_mode: RenderMode`. Update the docstring: the frame is either the polygon geodataframe or the point frame.
  - Add `render_mode: RenderMode = RenderMode.POLYGONS` as the last field of `RasterRequest`.
  - See data-model.md.
- [X] T004 Update every user of the renamed field for T003:
  - `src/uxview/render/raster.py`: in `_RasterJob.run`, pass `request.frame`, and for now pass `render_mode` through unused.
  - `src/uxview/main_window.py`: in `_on_viewport_changed`, use `frame=self._current_geodataframe` and `render_mode=RenderMode.POLYGONS`.
  - `tests/unit/test_raster_engine.py`: change the `ZoomRasterRequest(geodataframe=...)` constructions to `frame=..., render_mode=RenderMode.POLYGONS`.
  - The full suite must still pass with no behavior change.
- [X] T005 [P] Add a `global_grid_dataset` fixture to `tests/conftest.py` that returns `make_global_dataset(5.0)` from `tests/data/grids.py` (2,592 cells), with `Variable(name="v", display_name="v", has_time_dimension=False)`.
- [X] T006 Add `test_polygon_render_matches_pre_feature_golden_image` to `tests/unit/test_raster.py`, parametrized over `PlateCarree` and `Orthographic`.
  - Call `rasterize()` on `global_grid_dataset` with the exact T001 parameters, with `render_mode` left at its default.
  - If the installed datashader, numba or matplotlib version, or `platform.machine()`, differs from the JSON's `"environment"`, call `pytest.skip` with a message naming the mismatch and how to regenerate (check out the pre-feature commit and rerun `tests/data/make_polygon_golden.py`). Before skipping, still check `value_range` with `math.isclose(rel_tol=1e-6)`, so a real change in polygon output is caught on any machine.
  - Otherwise, assert that the image's RGBA bytes equal the golden PNG's bytes exactly, and that `value_range` equals the stored JSON value.
  - This guards SC-004 for every later task.

**Checkpoint**: The full suite passes, polygon output is pinned, and user-story work can begin.

---

## Phase 3: User Story 1 - Switch the plot to point rendering (Priority: P1) 🎯 MVP

**Goal**: A researcher can choose "Points" and see one colored, one-pixel point for each cell
that polygon mode draws, then switch back to an unchanged polygon view.

**Independent Test**: Open a dataset and select Points. Expect a points image, a legend
range from the point view, and `Render: Points` in the status bar. Select Polygons again
and expect the same image as before the switch (spec US1 acceptance scenarios 1–3).

### Tests for User Story 1 (write first; they must fail before implementation)

- [X] T007 [P] [US1] Add `test_point_cells_match_polygon_cells` to `tests/contract/test_raster_engine_contract.py`, parametrized over every name in `uxview.render.projection.COMMON_PROJECTIONS`.
  - Use `global_grid_dataset`.
  - Assert that `set(np.flatnonzero(build_cell_centers(ds, name).keep))` equals `set(np.unique(np.asarray(gdf["v"])).astype(int))`, where `gdf = ds.uxds["v"].to_geodataframe(periodic_elements="exclude", projection=get_projection(name))`.
  - Assert that `centers.x` and `centers.y` are all finite and have length `keep.sum()`.
  - For PlateCarree, assert 2,556 cells; for Orthographic, assert 1,296 (research.md §2).
  - See contracts/raster-engine.md.
- [X] T008 [P] [US1] Create `tests/unit/test_points.py` with these tests:
  - (a) `build_point_frame` returns columns `x`, `y`, `v`, with length `keep.sum()` and values equal to `values[keep]`. For a variable with a time dimension it uses the selected time step: use the `grid_path` + `multi_var_multi_time_data_path` fixtures with time step 2.
  - (b) Each isolated cell center fills exactly one pixel: aggregate a 3-row frame of well-separated points at 50×50 with `aggregate_and_shade(..., RenderMode.POINTS, ...)`. Assert that exactly 3 pixels are non-transparent in the image.
  - (c) Two points in the same pixel produce their mean in `value_range`: for values 1.0 and 3.0, expect `(2.0, 2.0)`.
  - (d) NaN values are skipped: for values `[nan, 5.0]`, expect `value_range == (5.0, 5.0)`.
  - (e) An empty frame and an all-NaN frame both return a blank image with a NaN `value_range` and do not raise.
  - (f) `full_extent(ds, "Robinson", RenderMode.POINTS, centers)` equals the min/max of `centers.x` and `centers.y`.
- [X] T009 [P] [US1] Add two tests to `tests/unit/test_selectors.py`, copying the projection-selector tests:
  - `test_render_mode_selector_lists_polygons_and_points_with_polygons_default`: exactly two items in that order, and `current_render_mode() is RenderMode.POLYGONS`.
  - `test_render_mode_selector_emits_signal_on_user_change`: selecting "Points" emits `selection_changed` with `RenderMode.POINTS`.
- [X] T010 [P] [US1] Add three tests to `tests/integration/test_main_window.py`:
  - `test_selecting_points_redraws_as_points_and_updates_status`: open `grid_path` + `multi_var_multi_time_data_path` and capture the polygon image. Select Points. Assert that the plot image differs, the colorbar was re-rendered, and the status bar contains `Render: Points`.
  - `test_switching_back_to_polygons_restores_the_polygon_image`: Polygons → Points → Polygons gives an image byte-identical to the first polygon image.
  - `test_choosing_points_before_opening_a_dataset_draws_in_points`: select Points on an empty window, then `open_paths(...)`. Assert that the first rendered image is the point image and the status bar shows `Render: Points`.

### Implementation for User Story 1

- [X] T011 [US1] Create `src/uxview/render/points.py` following contracts/raster-engine.md and data-model.md:
  - `@dataclass(frozen=True) class CellCenters(projection: str, keep: np.ndarray, x: np.ndarray, y: np.ndarray)`.
  - `build_cell_centers(dataset, projection) -> CellCenters`, with three steps:
    1. Set `keep[uxgrid.antimeridian_face_indices] = False`.
    2. Project `node_lon`/`node_lat` with `get_projection(projection).transform_points(ccrs.PlateCarree(), ...)`. Drop any cell where a corner with `face_node_connectivity >= 0` has a NaN x or y.
    3. Project `face_lon[keep]` / `face_lat[keep]`.
  - Put a MAIN-THREAD-ONLY docstring on `build_cell_centers`, citing the PROJ thread-safety note in `build_geodataframe`. Add a short comment citing research.md §2 for why the mask matches polygon mode and that it relies on central longitude 0.
  - `build_point_frame(dataset, variable, time_step, centers) -> pandas.DataFrame`: select the slice exactly as `build_geodataframe()` does (`isel` on `dataset.time_dim` when `variable.has_time_dimension`). Return `DataFrame({"x": centers.x, "y": centers.y, variable.name: values[centers.keep]})`.
- [X] T012 [US1] Update `src/uxview/render/raster.py`:
  - **`aggregate_and_shade`**: rename `geodataframe` to `frame` and add a `render_mode: RenderMode` parameter after it.
    - For `POLYGONS`, keep the existing `canvas.polygons(frame, geometry="geometry", agg=ds.mean(variable_name))` call unchanged.
    - For `POINTS`, call `canvas.points(frame, "x", "y", agg=ds.mean(variable_name))`, with no `tf.spread` / `dynspread`.
    - Shading, the value range and the QImage conversion stay shared and unchanged.
  - **`full_extent(dataset, projection, render_mode=RenderMode.POLYGONS, centers=None)`**: for POINTS, return the bounds of `centers.x` / `centers.y`. If `centers` is None, build them.
  - **`rasterize()`**: build a point frame or a geodataframe according to `request.render_mode`.
  - **`_RasterJob.run`**: pass `request.render_mode`.
  - Update the docstrings that say "geodataframe" where they now mean either frame.
  - T006 must still pass.
- [X] T013 [P] [US1] Create `src/uxview/widgets/render_mode_selector.py` as a copy of `ProjectionSelector`'s structure:
  - A `QLabel("Render:")` and a `QComboBox` filled with `[m.value for m in RenderMode]`, initially `DEFAULT_RENDER_MODE.value`.
  - A `selection_changed = Signal(object)` that emits `RenderMode(text)` from `currentTextChanged`.
  - `current_render_mode() -> RenderMode`.
  - See contracts/render-mode-selector.md.
- [X] T014 [US1] Wire point mode into `src/uxview/main_window.py`:
  - **State**: add `self._current_render_mode = DEFAULT_RENDER_MODE` and `self._current_cell_centers: CellCenters | None = None`. Rename `self._current_geodataframe` to `self._current_frame`.
  - **Selector**: create a `RenderModeSelector`, add it to `_controls_layout` right after `_projection_selector`, and connect it to a new `_on_render_mode_changed(mode)`.
    - That method stores the mode. If a dataset is open, it calls `_render_current_selection(extent=self._current_extent())` and refreshes the status bar (FR-004, FR-006).
  - **Centers cache**: add `_cell_centers()`. It returns the cached `CellCenters` when the cache matches `self._current_projection`, and otherwise builds and caches new ones.
  - **`_render_current_selection`**: in POINTS, build `self._current_frame` with `build_point_frame(..., self._cell_centers())`; in POLYGONS, keep using `build_geodataframe`. Then pass `self._current_render_mode` to `aggregate_and_shade`.
  - **`open_paths`**: set `self._current_cell_centers = None` before rendering. Compute the initial extent with `full_extent(dataset, projection, self._current_render_mode, centers)`, where `centers` comes from `_cell_centers()` only in POINTS mode.
  - **`_status_text`**: append ` | Render: {self._current_render_mode.value}` (FR-009).
  - T007–T010 must now pass.

**Checkpoint**: User Story 1 is fully functional and testable on its own. This is the MVP.

---

## Phase 4: User Story 2 - Keep the chosen mode while exploring (Priority: P1)

**Goal**: The chosen mode stays in effect across variable, time step, colormap and
projection changes, zoom and pan, and opening another dataset. Switching modes keeps the
zoom.

**Independent Test**: Select Points, then change each of variable, time step, colormap and
projection in turn, zoom, pan and open another dataset. After each action the plot is still
in Points. Switching modes while zoomed in keeps the extent (spec US2 acceptance
scenarios 1–4, SC-005).

### Tests for User Story 2 (write first; they must fail before implementation)

- [X] T015 [P] [US2] Add these tests to `tests/integration/test_main_window.py`:
  - `test_points_mode_persists_across_variable_time_step_and_colormap_changes`: after each change, the status bar contains `Render: Points` and the selector still reads Points.
  - `test_points_mode_persists_across_projection_change_and_rebuilds_centers`: switch to Robinson in Points. Assert that `window._current_cell_centers.projection == "Robinson"`, and that the plot extent was reset to `full_extent(..., RenderMode.POINTS, centers)`.
  - `test_points_mode_persists_when_opening_another_dataset`: assert that the cached centers belong to the new dataset, meaning `keep` has the new grid's length.
  - `test_switching_render_mode_while_zoomed_keeps_the_extent`: zoom in (the same pattern as `test_changing_variable_while_zoomed_in_preserves_the_zoomed_extent`), switch to Points and back, and assert that `PlotView.current_extent` is unchanged both times.
  - `test_zoom_in_points_mode_submits_point_frame`: monkeypatch `RasterEngine.submit` to capture the request. Zoom, then assert `request.render_mode is RenderMode.POINTS` and that `request.frame` has columns `x`, `y` and the variable.
  - `test_pan_in_points_mode_keeps_points`: in point mode, simulate a click-drag pan on `window._plot_view.viewport()` with `qtbot.mousePress`, `mouseMove` and `mouseRelease`. Capture the submitted request as in the zoom test, and assert `request.render_mode is RenderMode.POINTS` and that `request.x_range` moved.
- [X] T016 [P] [US2] Add `test_submit_aggregates_point_frame_on_background_thread` to `tests/unit/test_raster_engine.py`. Submit a `ZoomRasterRequest(frame=<3-point DataFrame>, render_mode=RenderMode.POINTS, ...)` and assert that `result_ready` emits a result with the requested extent and 3 non-transparent pixels.

### Implementation for User Story 2

- [X] T017 [US2] Update `src/uxview/main_window.py`:
  - **`_on_viewport_changed`**: build `ZoomRasterRequest(frame=self._current_frame, render_mode=self._current_render_mode, ...)`, replacing T004's hard-coded POLYGONS.
  - **`_on_projection_changed`**: set `self._current_cell_centers = None` before rendering, and reset to `full_extent(..., self._current_render_mode, centers)`.
  - **`_current_extent()`**: its fallback calls the mode-aware `full_extent`.
  - **Leave alone**: `_on_variable_changed`, `_on_time_step_changed` and `_on_colormap_changed` reuse the cached centers through `_cell_centers()` and must not invalidate them (SC-002).
  - T015 and T016 must now pass.

**Checkpoint**: User Stories 1 and 2 both work on their own and together.

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T018 [P] Extend `tests/unit/test_raster_benchmark.py` with point-mode performance tests on a global 0.25° grid of about 1 million cells, built with `make_global_face_vertices(0.25)` from `tests/data/grids.py` (T001).
  - Register a `slow` marker in `pyproject.toml` under `[tool.pytest.ini_options]` with `markers = ["slow: ~1M-cell benchmarks"]` and `addopts = "-m 'not slow'"`, so the default `pytest tests/` run stays fast. Mark these tests with it.
  - `test_switch_to_points_within_2s` (SC-001): time `build_cell_centers` + `build_point_frame` + `aggregate_and_shade(POINTS)` and assert the total is at most 2.0 s. Warm datashader's point JIT once on a tiny frame first, as noted in the existing benchmark comment.
  - `test_points_variable_change_at_most_half_polygon_time` (SC-002): with cached centers, time `build_point_frame` + aggregation, and compare it with the polygon path for the same change (with the grid geodataframe cache warm). Assert a ratio of 0.5 or less.
  - `test_points_reaggregation_not_slower_than_polygons` (SC-003): time one re-aggregation in each mode on the same extent, and assert that points take no longer than polygons.
  - `test_switch_back_to_polygons_not_slower_than_baseline` (SC-001, second half): starting in point mode with centers cached, time `build_geodataframe` + `aggregate_and_shade(POLYGONS)` for the same view. Assert it is at most 1.2 × the first-draw time for that projection in `tests/data/polygon_baseline_timings.json` (written by T002). The 20% margin absorbs timing noise between runs. The baseline is valid only on the machine that ran T002, which is where the slow tests run. It includes datashader's one-time compile cost, so run this test in its own process (`pytest -m slow -k switch_back`) so it pays the same cost.
- [X] T019 Rerun `tests/data/bench_render_modes.py` (from T002) after the change. Add the "After" table (polygons and points) to `specs/002-point-render-mode/benchmarks.md`, and add the memory cost of the cached centers at 1M cells (about 17 MB, plan.md). These numbers go in the PR description, as the constitution's Performance gate requires.
- [X] T020 [P] Update `README.md`: add the "Render: Polygons | Points" control to the usage section, with one sentence on when to use Points (faster on very large grids; one pixel per cell).
- [X] T021 Run `ruff check src tests` and `mypy src`, and fix every error (Code Quality gate).
- [X] T022 Run `pytest tests/`, which leaves out the slow tests, and then run `pytest -m slow tests/unit/test_raster_benchmark.py -s` once, on the machine that produces the PR benchmark numbers. Both must pass, and T006's golden-image test must still pass byte for byte.
- [X] T023 Do the manual pass in `specs/002-point-render-mode/quickstart.md` (steps 1–6) in the running desktop app, with a dataset of at least 1M cells. Record the results under a "Manual verification" heading in `specs/002-point-render-mode/benchmarks.md` (UX Consistency gate).

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: T001 → T002. Both MUST finish before any `src/` edit. T002 needs T001's `tests/data/grids.py`.
- **Foundational (Phase 2)**: Depends on Phase 1. T003 → T004. T005 can run alongside T003 and T004. T006 runs after T004 and T005 (it needs T005's fixture and T001's golden files). Phase 2 blocks both user stories.
- **User Story 1 (Phase 3)**: Depends on Phase 2.
- **User Story 2 (Phase 4)**: Depends on Phase 2 **and on US1's T011–T014**, because it changes how the point-mode state that US1 introduces is kept. It is tested on its own through T015 and T016.
- **Polish (Phase 5)**: Depends on US1 and US2. T018 needs T011 and T012. T019 needs T002 and the finished code.

### Within each user story

- Write the tests first and confirm they fail.
- US1 order: T011 (`points.py`) → T012 (`raster.py`) → T014 (`main_window.py`). T013 (the widget) can run alongside T011 and T012.
- US2 order: T017 after T015 and T016.

### Parallel Opportunities

- Phase 1: none (T001 → T002).
- Phase 2: T005 can run alongside T003 and T004. T006 runs after T004 and T005.
- US1 tests: T007 ∥ T008 ∥ T009 ∥ T010 (four different files). US1 code: T013 ∥ (T011 → T012).
- US2 tests: T015 ∥ T016.
- Polish: T018 ∥ T020.

---

## Parallel Example: User Story 1

```bash
# All US1 tests together (each in a different file):
Task: "T007 Contract test: point cell set == polygon cell set for every projection in tests/contract/test_raster_engine_contract.py"
Task: "T008 Point frame / one-pixel / mean / NaN / empty tests in tests/unit/test_points.py"
Task: "T009 RenderModeSelector tests in tests/unit/test_selectors.py"
Task: "T010 Points redraw / restore / pre-open tests in tests/integration/test_main_window.py"

# Then the widget alongside the render pipeline:
Task: "T013 RenderModeSelector in src/uxview/widgets/render_mode_selector.py"
Task: "T011 → T012 points.py then raster.py dispatch"
```

## Parallel Example: User Story 2

```bash
Task: "T015 Mode-persistence and extent tests in tests/integration/test_main_window.py"
Task: "T016 Background point aggregation test in tests/unit/test_raster_engine.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Phase 1: capture the golden images and baseline timings **before touching `src/`**.
2. Phase 2: model rename and fixtures. Pin polygon output (T006).
3. Phase 3: US1. **Stop and validate**: run quickstart steps 1 and 5. Polygons must still match the golden images.

### Incremental Delivery

1. Setup + Foundational → no behavior change, and the suite is green.
2. + US1 → a researcher can switch to Points and back (the MVP).
3. + US2 → the mode sticks through every other interaction, and zoom and pan work in Points.
4. Polish → benchmarks, README, lint and types, manual pass, PR with before/after numbers.

---

## Notes

- [P] means a different file and no dependency on an unfinished task.
- Polygon mode must stay byte-identical throughout (SC-004). If T006 fails at any point, stop and fix the regression before continuing.
- Out of scope (research.md §7): the uxarray duplicate-row bug in the projected polygon geodataframe. Do not change polygon internals to work around it.
- Commit after each task or logical group, on branch `002-point-render-mode`.
- CI runs the default suite on every PR. The slow benchmarks run on the benchmark machine, and their output goes in the PR description (constitution: Performance gate).
