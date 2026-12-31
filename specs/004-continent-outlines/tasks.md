# Tasks: Continent Outlines Overlay

**Input**: Design documents from `/specs/004-continent-outlines/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/overlays.md, quickstart.md

**Tests**: Required. Constitution II says every feature needs automated tests. Within each phase, write the tests first and confirm they fail before implementing.

**Organization**: Tasks are grouped by user story so each story can be built and tested on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: the user story the task belongs to (US1–US3)

## Path Conventions

Single project: `src/uxview/`, `tests/`, `scripts/` at the repository root.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**:
- Record the "before" numbers the constitution's Performance gate asks for.
- Produce and package the bundled outline data.

- [X] T001 Record baseline numbers in `specs/004-continent-outlines/benchmarks.md` (new), measured on the unchanged code at ~1M cells (`tests.data.grids.make_global_dataset(0.25)`, 1000×600):
  - one re-aggregate (`aggregate_and_shade` on an already-built frame) at the full view and at an 8× zoom, in Polygons and in Points, for PlateCarree, Robinson and Orthographic;
  - the time of a projection change: frame rebuild plus first draw.

  Use the warm-up and best-of-5 approach from `tests/data/bench_render_modes.py`.
- [X] T002 [P] In `pyproject.toml`:
  - add `"pyarrow>=14"` to `dependencies`;
  - add `[tool.setuptools.package-data]` with `uxview = ["resources/outlines/*.parquet", "resources/outlines/README.md"]`.

  (research.md §2)
- [X] T003 [P] Create the developer-only script `scripts/build_outlines.py`. For each level it:
  - fetches the two Natural Earth layers with `cartopy.io.shapereader.natural_earth(resolution, category, name)`:
    - coarse: `110m`; detailed: `10m`;
    - layers: `physical/coastline` and `cultural/admin_0_boundary_lines_land`;
  - reads them with GeoPandas, keeps only the geometry, and sets EPSG:4326;
  - concatenates them and runs `explode(index_parts=False)` so every row is a LineString;
  - for the detailed level, runs `simplify(0.005, preserve_topology=True)`;
  - drops empty geometries and any with fewer than 2 points;
  - writes `src/uxview/resources/outlines/{coarse,detailed}.parquet` with `to_parquet(compression="zstd")`;
  - prints the point counts and file sizes.

  Add a module docstring with the run command.
- [X] T004 Run `python scripts/build_outlines.py` to create `src/uxview/resources/outlines/coarse.parquet` (~0.12 MB) and `detailed.parquet` (~2.7 MB). Write `src/uxview/resources/outlines/README.md` with:
  - the source (Natural Earth, public domain) and the layers;
  - the Natural Earth version;
  - the simplification tolerance;
  - the regeneration command.

  Depends on T003.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The `render/outlines.py` module: load the bundled lines, project them, and pick a detail level (contracts/overlays.md §2, data-model.md). Every user story depends on it.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T005 [P] Add failing tests for loading in `tests/unit/test_outlines.py` (new):
  - `load_outlines(level)` for both levels returns a non-empty GeoSeries of LineStrings;
  - all coordinates are finite, with lon in [-180, 180] and lat in [-90, 90];
  - the coarse level has fewer points than the detailed level;
  - a second call returns the cached object (`is`);
  - **offline (FR-009, SC-005)**: with `cartopy.io.shapereader.natural_earth` monkeypatched to raise, and `socket.socket.connect` monkeypatched to raise, `load_outlines.cache_clear()` followed by loading both levels still succeeds.
- [X] T006 [P] Add failing tests for projection in `tests/unit/test_outlines.py`, parametrized over `COMMON_PROJECTIONS`. For `project_outlines(name)`:
  - `projection == name`;
  - both frames are non-empty;
  - every coordinate is finite and every line has ≥ 2 points;
  - **no segment is longer than `full_width / 2`** (FR-008: no lines across the map at 180°);
  - `full_width > 0`.

  Also add:
  - **Orthographic**: `project_outlines("Orthographic")` has fewer points than the source, i.e. the far side is dropped (US2 scenario 4). No projected point lies outside the globe's disk, radius `get_projection("Orthographic").x_limits[1]` plus 1 m tolerance.
  - **Alignment (SC-002)**: for one coarse source point, its projected coordinates equal `get_projection(name).transform_points(PlateCarree(), lon, lat)`, the same transform UXarray uses for the data.
- [X] T007 [P] Add failing tests for `ProjectedOutlines.for_view` in `tests/unit/test_outlines.py`:
  - it returns `coarse` for a view width of `full_width`, and for one just wider than `full_width / DETAIL_ZOOM`;
  - it returns `detailed` for a view width of exactly `full_width / DETAIL_ZOOM`, and for anything narrower;
  - `DETAIL_ZOOM == 2.0` (FR-010a).
- [X] T008 Implement `src/uxview/render/outlines.py` per contracts/overlays.md §2 and research.md §3, §5:
  - `OutlineLevel(StrEnum)`;
  - `DETAIL_ZOOM = 2.0`;
  - `load_outlines(level)`: `functools.cache`, `geopandas.read_parquet` from `importlib.resources.files("uxview") / "resources" / "outlines" / f"{level}.parquet"`;
  - frozen `ProjectedOutlines` with `for_view()`;
  - `project_outlines(projection)`, with a docstring marking it MAIN-THREAD ONLY. It:
    - runs `shapely.get_coordinates(..., return_index=True)`;
    - calls `get_projection(name).transform_points(ccrs.PlateCarree(), lon, lat)`;
    - splits lines where coordinates are non-finite;
    - drops pieces with fewer than 2 points;
    - rebuilds the lines with `shapely.linestrings(coords, indices=...)` into geometry-only GeoDataFrames;
    - sets `full_width` to the coarse frame's x-span.

  Make T005–T007 pass. Depends on T004.

**Checkpoint**: `pytest tests/unit/test_outlines.py` passes and the full suite is still green.

---

## Phase 3: User Story 1 - See where the continents are (Priority: P1) 🎯 MVP

**Goal**: Opening a dataset with default settings shows thin black coastlines and country borders on top of the data.

**Independent Test**: Open a global dataset with default settings. The plot shows black outlines over the data along the true coasts and borders. **Overlays → Continental Boundaries** exists and is checked.

### Tests for User Story 1 ⚠️

- [X] T009 [P] [US1] Add failing tests in `tests/unit/test_raster.py` for `aggregate_and_shade(..., outlines=...)`. Build a synthetic `ProjectedOutlines`: one horizontal LineString across a small point frame's extent in both `coarse` and `detailed`. Check:
  - pixels on the line's row are opaque black `(0, 0, 0, 255)`, both where data is drawn and where the canvas is empty (FR-004, edge case);
  - every pixel off the line equals the `outlines=None` render;
  - `value_range` and `extend` are the same with and without outlines;
  - **SC-006**: `outlines=None` gives bytes identical to a call that omits the argument.

  The existing golden-image tests stay unchanged and must still pass.
- [X] T010 [P] [US1] Add failing tests in `tests/integration/test_main_window.py` (*changed during implementation:* in a new `tests/integration/test_overlays.py`, to keep the 775-line file from growing; T014 and T017 go there too):
  - the menu bar's actions are titled `&File` then `&Overlays` (FR-001);
  - `&Overlays` holds exactly one action, `&Continental Boundaries`, that is checkable and checked right after `MainWindow()` and after `MainWindow(render_mode=RenderMode.POINTS)` (FR-002, FR-003);
  - after `open_paths()` on the `global_grid_dataset` fixture (patch `uxview.main_window.open_dataset`), the plot image contains opaque black pixels, and the same render with the action unchecked before opening contains none (FR-004).

### Implementation for User Story 1

- [X] T011 [US1] In `src/uxview/render/raster.py`, add `outlines: ProjectedOutlines | None = None` as the last parameter of `aggregate_and_shade`. When it is given:
  - *Changed during implementation (T021, research.md §4)*: the lines are drawn by `render.outlines.draw_outlines()` with PIL and composited with `Image.alpha_composite`, replacing the steps below; datashader's version cost 1.8 s of numba compile on the first plot;
  - ~~after shading the data, draw `canvas.line(outlines.for_view(x_range), geometry="geometry", agg=ds.any())`~~;
  - shade that with `cmap=["black"]`;
  - ~~combine with `tf.stack(shaded, lines)` before `to_qimage`~~.

  Update the docstring. Make T009 pass. Depends on T008.
- [X] T012 [US1] In `src/uxview/main_window.py`:
  - after the File menu, add `overlays_menu = self.menuBar().addMenu("&Overlays")` and `self._outlines_action = QAction("&Continental Boundaries", self, checkable=True, checked=True)`;
  - add `self._projected_outlines: ProjectedOutlines | None = None`;
  - add a helper `_outline_overlay() -> ProjectedOutlines | None`. It returns `None` when the action is unchecked. Otherwise it returns the cache, rebuilding it with `project_outlines(self._current_projection)` when the cache is missing or its `projection` differs (main thread only);
  - pass `outlines=self._outline_overlay()` in `_render_current_selection`.

  Make T010 pass. Depends on T011.

**Checkpoint**: US1 works on its own: default plots show outlines, and the menu exists and is checked.

---

## Phase 4: User Story 2 - Outlines follow every view change (Priority: P1)

**Goal**: Outlines stay correctly placed through zoom, pan, projection, render mode, variable, time step and colormap changes. They switch to detailed lines when zoomed in.

**Independent Test**: With outlines on, zoom and pan into a coastline, change projection (including Orthographic), switch render mode, change the time step and the colormap. The outlines stay aligned after every change, and there are no streaks at 180°.

### Tests for User Story 2 ⚠️

- [X] T013 [P] [US2] Add a failing test in `tests/contract/test_raster_engine_contract.py`. A `ZoomRasterRequest` with `outlines=` the synthetic `ProjectedOutlines` from T009, submitted to `RasterEngine`, yields a `result_ready` image with the black line pixels. With `outlines=None` (the default) the image has none.
- [X] T014 [P] [US2] Add failing tests in `tests/integration/test_main_window.py`, using the `global_grid_dataset` fixture and `RasterEngine.submit` patched to capture requests:
  - after `_plot_view.viewport_changed` is emitted (zoom/pan), the captured `ZoomRasterRequest.outlines` is the window's `ProjectedOutlines` (FR-006);
  - after changing the projection to Orthographic, `_projected_outlines.projection == "Orthographic"`, and the new plot still contains black pixels (US2 scenarios 2 and 4);
  - after switching render mode to Points, then changing the time step and the colormap, each plot still contains black pixels (US2 scenario 3);
  - `project_outlines` is called once per projection, not again on a variable, time-step, colormap or render-mode change, or on pan/zoom. Check by patching it with a counting wrapper.

### Implementation for User Story 2

- [X] T015 [US2] In `src/uxview/render/models.py`, add `outlines: ProjectedOutlines | None = None` as the last field of `ZoomRasterRequest`, with a docstring and a `TYPE_CHECKING` import. In `src/uxview/render/raster.py`, pass `outlines=request.outlines` in `_RasterJob.run`. Make T013 pass. Depends on T011.
- [X] T016 [US2] In `src/uxview/main_window.py`, pass `outlines=self._outline_overlay()` when building the `ZoomRasterRequest` in `_on_viewport_changed`. The projection is rebuilt lazily through the `projection` check from T012. Make T014 pass. Depends on T012 and T015.

**Checkpoint**: US1 and US2 both work. Outlines follow every view change and switch detail with zoom.

---

## Phase 5: User Story 3 - Turn outlines off and on (Priority: P2)

**Goal**: **Overlays → Continental Boundaries** hides and shows the outlines immediately, keeping the current zoom. A hidden state lasts until the user turns it back on.

**Independent Test**: With a dataset open and zoomed in, toggle the item off and on. The outlines disappear and reappear within 0.5 s, the zoom is kept, the data is unchanged, and the hidden state survives pan, projection change and opening another dataset.

### Tests for User Story 3 ⚠️

- [X] T017 [P] [US3] Add failing tests in `tests/integration/test_main_window.py`, using the `global_grid_dataset` fixture and `qtbot.waitSignal(window._raster_engine.result_ready)`:
  - **Off**: zoom in via `viewport_changed`, then `_outlines_action.setChecked(False)`. The displayed image has no black outline pixels. `_plot_view.current_extent` is unchanged. `build_geodataframe` and `build_point_frame` are not called; patch them with counters (FR-007, US3 scenario 1).
  - **On again**: `setChecked(True)` brings back black pixels at the same extent (US3 scenario 2).
  - **Persists**: with the action unchecked, emit `viewport_changed`, change the projection, and call `open_paths()` again. No plot contains black outline pixels, and `_outlines_action.isChecked()` is still `False` (US3 scenario 3).
  - **No dataset**: toggling on a fresh `MainWindow()` raises nothing and submits no request (edge case).
  - **Keyboard (FR-011)**: the menu title is `&Overlays`, the action text is `&Continental Boundaries`, and `_outlines_action.isCheckable()` is true. Then `qtbot.keyClick(window, Qt.Key_O, Qt.AltModifier)` opens the Overlays menu (`overlays_menu.isVisible()`), and `Qt.Key_C` toggles the action. Mark the test skip on platforms whose menu bar is native (macOS) if `menuBar().isNativeMenuBar()`. *Changed during implementation:* the test calls `menuBar().setNativeMenuBar(False)`, so it runs on macOS too. QTest delivers keys directly to a widget, bypassing Qt's shortcut map, so Alt+O is sent to the menu bar. Qt disables single-letter menu mnemonics on macOS, so the item is chosen with Down + Enter instead of C.

### Implementation for User Story 3

- [X] T018 [US3] In `src/uxview/main_window.py`, connect `_outlines_action.toggled` to `_on_outlines_toggled(checked: bool)`:
  - with no dataset or no `_current_frame`, it returns;
  - otherwise it calls `self._on_viewport_changed(*self._plot_view.current_extent, width, height)` with the current viewport size, so the existing frame is re-aggregated at the current extent through `RasterEngine` with the new outline state.

  Make T017 pass. Depends on T016.

**Checkpoint**: All three stories work on their own and together.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T019 [P] Add slow benchmarks (`@pytest.mark.slow`) in `tests/unit/test_raster_benchmark.py`, at ~1M cells (`make_global_dataset(0.25)`), 1000×600, best of 5 after a warm-up:
  - **SC-003 (amended)**: one re-aggregate with outlines on vs off, for Polygons and Points at the full view and at an 8× zoom. Assert `on - off <= max(0.20 * off, 0.025)`.
  - **SC-004**: `_on_outlines_toggled` on a `MainWindow` with the dataset open, timed until `result_ready`, in Polygons. Assert ≤ 0.5 s. If it fails, use the fallback in research.md §6 (keep the last shaded data image and re-composite only the lines) and record it in plan.md.
  - **Projection change**: print the extra time `project_outlines` adds (expected ~0.1 s; recorded, not asserted).
- [X] T020 [P] Update `README.md` (FR-012):
  - describe the **Overlays → Continental Boundaries** menu item: coastlines and country borders, on at every start, detail that increases when zoomed in, works offline;
  - add a line about regenerating the data with `scripts/build_outlines.py`.
- [X] T021 Run `pytest -m slow` and the T001 measurements again on the finished code. Record the after numbers and the before/after comparison in `specs/004-continent-outlines/benchmarks.md`. State whether SC-003 and SC-004 pass, and the final `DETAIL_ZOOM`. Depends on T018 and T019.
- [X] T022 Run the offline check (quickstart.md §2; *done as a simulated first run with an empty cartopy data folder and the network patched off, see benchmarks.md; the real Wi-Fi-off check is folded into T024*) and record the result in `specs/004-continent-outlines/benchmarks.md`.
- [X] T023 Run `ruff check .`, `mypy src` and `pytest`; all clean. Also check that the wheel includes the data: `python -m pip wheel . --no-deps -w /tmp/uxview-wheel` and `unzip -l` show both `.parquet` files.
- [X] T024 Manual pass (constitution III): the project owner runs quickstart.md §3 (12 steps) in the running app. Record the outcome in `specs/004-continent-outlines/benchmarks.md`. Tune `DETAIL_ZOOM` if the switch looks jarring (step 4–5), then re-run T019.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: T001, T002 and T003 can start at once. T004 needs T003.
- **Foundational (Phase 2)**: needs T004 (data files). T005–T007 are written first, in parallel; T008 makes them pass.
- **US1 (Phase 3)**: needs Phase 2.
- **US2 (Phase 4)**: needs US1's T011 (drawing) and T012 (the cache and helper).
- **US3 (Phase 5)**: needs US2's T016, because the toggle reuses the zoom request path.
- **Polish (Phase 6)**: T019 and T020 can start after US3. T021 needs T019. T024 comes last.

### User Story Dependencies

- **US1 (P1)**: independent once the foundation exists. It is the MVP.
- **US2 (P1)**: extends US1's drawing to the background pan/zoom path.
- **US3 (P2)**: builds on US1's menu action and US2's request path.

The stories touch the same `main_window.py`, so they are done in order, not in parallel.

### Parallel Opportunities

- Phase 1: T001, T002, T003.
- Phase 2: T005, T006, T007 (the same new test file, written together as one batch of tests).
- US1: T009 (`test_raster.py`) and T010 (`test_main_window.py`).
- US2: T013 (contract test) and T014 (integration test).
- Polish: T019 and T020.

## Parallel Example: User Story 1

```text
Task: "T009 [US1] aggregate_and_shade outline pixel tests in tests/unit/test_raster.py"
Task: "T010 [US1] Overlays menu + default outlines integration tests in tests/integration/test_main_window.py"
```

## Implementation Strategy

### MVP first (US1)

Do Phases 1 and 2, then US1. Stop and check that a default plot shows outlines and the menu is
checked. Pan and zoom would still drop the outlines until US2 is done, so the MVP isn't
shippable on its own; US1 and US2 together (both P1) are the first releasable increment.

### Incremental delivery

1. Setup plus Foundational: data bundled; module tested.
2. US1: outlines on the first plot.
3. US2: outlines through every view change. This is the first releasable point.
4. US3: the toggle.
5. Polish: benchmarks, README, offline check, manual pass, then the PR.
