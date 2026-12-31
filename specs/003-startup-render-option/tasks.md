# Tasks: Choose the Render Mode at Startup

**Input**: Design documents from `/specs/003-startup-render-option/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/cli.md, quickstart.md

**Tests**: Required. Constitution II says every feature needs automated tests. Within each phase, write the tests first and confirm they fail before implementing.

**Organization**: Tasks are grouped by user story so each story can be built and tested on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: the user story the task belongs to (US1–US4)

## Path Conventions

Single project: `src/uxview/`, `tests/` at the repository root.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Record the "before" numbers the constitution's Performance gate asks for, before any code changes.

- [X] T001 Record baseline numbers in `specs/003-startup-render-option/benchmarks.md` (new), measured on the unchanged code:
  - time from `MainWindow.open_paths()` to the first plot at ~1M cells (`tests.data.grids.make_global_dataset(0.25)`, with `uxview.main_window.open_dataset` patched to return it), starting in Polygons, and in Points with the selector set before opening (as in research.md §1);
  - the wall time of `python -m uxview --render pointz`, which currently fails after about 3.3 s (research.md §3).

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Let the window be built already in a given render mode. Every user story depends on this.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 [P] Add failing tests in `tests/unit/test_selectors.py`:
  - `RenderModeSelector(initial=RenderMode.POINTS).current_render_mode()` is `POINTS`, and its combo shows "Points";
  - `RenderModeSelector()` still starts on `POLYGONS`;
  - ~~constructing with an `initial` emits no `selection_changed`~~ *Changed during implementation:* nothing can connect to the signal until after construction, so a signal during construction can't be observed. The code sets the text before connecting, so none is fired. The test instead checks that a selector started on Points still emits on a later change to Polygons.
- [X] T003 [P] Add failing tests in `tests/integration/test_main_window.py`:
  - `MainWindow(render_mode=RenderMode.POINTS)` has `_current_render_mode is RenderMode.POINTS`, and its `_render_mode_selector.current_render_mode()` is `POINTS`;
  - `MainWindow()` still starts in `POLYGONS`.
- [X] T004 Add the keyword argument `initial: RenderMode = DEFAULT_RENDER_MODE` to `RenderModeSelector.__init__` in `src/uxview/widgets/render_mode_selector.py`. Set the combo's text from it *before* connecting `currentTextChanged`, so construction emits nothing (contracts/cli.md).
- [X] T005 Add the keyword argument `render_mode: RenderMode = DEFAULT_RENDER_MODE` to `MainWindow.__init__` in `src/uxview/main_window.py`. Set `self._current_render_mode = render_mode`, and build `RenderModeSelector(central, initial=render_mode)`. Depends on T004.

**Checkpoint**: T002 and T003 pass; the full suite is still green. The window can now start in either mode.

---

## Phase 3: User Story 1 - Start a large dataset directly in Points (Priority: P1) 🎯 MVP

**Goal**: `uxview --render points FILES…` draws the first plot as points, never building polygons first.

**Independent Test**: Run `uxview --render points` on a ≥1M-cell dataset. The first plot is points, the selector and status bar say Points, and the first plot is at least 2× faster than with `--render polygons`.

### Tests for User Story 1 ⚠️

- [X] T006 [P] [US1] Add failing tests in `tests/unit/test_cli.py`:
  - `parse_args(["--render", "points", "a.nc"]).render is RenderMode.POINTS`;
  - letter case: `Points` and `POINTS` give the same result (FR-007);
  - the option between files: `["grid.nc", "--render", "points", "data.nc"]` gives files `[grid.nc, data.nc]` and `POINTS` (research.md §2);
  - repeated options, last wins: `["--render", "points", "--render", "polygons"]` gives `POLYGONS`;
  - `main()` passes the mode on: monkeypatch `sys.argv` and `uxview.app.run`, then assert `run` received `render_mode=RenderMode.POINTS` and the files.
- [X] T007 [P] [US1] Add failing integration tests in `tests/integration/test_main_window.py`, using the conftest `grid_path` and `multi_var_multi_time_data_path`:
  - `MainWindow(render_mode=RenderMode.POINTS)` then `open_paths(...)` gives:
    - the selector on Points;
    - a status bar containing `Render: Points`;
    - `_current_frame` columns starting `["x", "y"]`.
  - With `uxview.main_window.build_geodataframe` and `uxview.main_window.full_extent` wrapped in counters, `build_geodataframe` is never called and `full_extent` is never called in POLYGONS mode during that open (FR-002, SC-002).
  - Switching the selector to Polygons afterwards redraws with a polygon frame, which has a `geometry` column (FR-006).
- [X] T008 [P] [US1] Add a `@pytest.mark.slow` test in `tests/unit/test_raster_benchmark.py`: time to first plot per starting mode (SC-001).
  - **Do not use the shared `million_cell_dataset` fixture.** An earlier slow test in this file warms uxarray's polygon cache on it (`build_geodataframe(...)  # warm uxarray's grid cache`), which would make the Polygons timing artificially fast and order-dependent. Build a fresh `tests.data.grids.make_global_dataset(0.25)` for each mode inside the test.
  - Use `qtbot`, with `uxview.main_window.open_dataset` monkeypatched to return that fresh dataset.
  - Time `MainWindow(render_mode=mode)` + `resize(900, 600)` + `show()` + `open_paths(["x"])` for POINTS, then POLYGONS.
  - Don't pre-warm either path: a real launch is cold, and both modes are measured cold. Record this in the test's docstring.
  - Print both times and assert `points_time * 2 <= polygons_time`.

### Implementation for User Story 1

- [X] T009 [US1] In `src/uxview/__main__.py`, add `--render` (contracts/cli.md):
  - `type=str.lower`, `choices=("points", "polygons")`, `default="polygons"`, `metavar="{points,polygons}"`;
  - help text saying "polygons" fills each cell (best for coarse grids) and "points" draws one pixel per cell center (much faster on very large grids), that it can be changed later in the window, and the default;
  - switch to `parser.parse_intermixed_args(argv)`;
  - map the value to `RenderMode` through a module-level table `{"points": RenderMode.POINTS, "polygons": RenderMode.POLYGONS}`, use its keys as `choices`, and store the result in `args.render` (research.md §4);
  - `main()` calls `run(argv=sys.argv[:1], files=args.files or None, render_mode=args.render)`.
- [X] T010 [US1] In `src/uxview/app.py`, add the keyword argument `render_mode: RenderMode = DEFAULT_RENDER_MODE` to `run()` and construct `MainWindow(render_mode=render_mode)`. Keep the existing show-then-open order and docstring, and add one line about the mode. Depends on T005.

**Checkpoint**: T006–T008 pass. `uxview --render points FILES…` starts in Points with no polygon work.

*Implementation notes:*
- T010 also needed `tests/unit/test_app.py` updated, a file this task list didn't name. Its two `FakeWindow` stand-ins for `MainWindow` took no arguments. They now accept `render_mode`, and a new test checks that `run()` passes the mode through and defaults to Polygons.
- T007's window tests passed as soon as they were written, because they exercise `MainWindow(render_mode=...)` from T005. A separate check confirmed the polygon-work counter does see polygon builds when starting in Polygons.
- T008 result: first plot 0.60 s (Points) against 4.49 s (Polygons), 7.5×.

---

## Phase 4: User Story 2 - Start explicitly in Polygons (Priority: P2)

**Goal**: `--render polygons`, and no option at all, both start in Polygons exactly as today.

**Independent Test**: `uxview --render polygons FILES…` and `uxview FILES…` both give a polygon first plot with the selector on Polygons.

### Tests for User Story 2 ⚠️

- [X] T011 [P] [US2] Add tests in `tests/unit/test_cli.py`:
  - `parse_args(["--render", "polygons", "a.nc"]).render is RenderMode.POLYGONS`;
  - `parse_args(["a.nc"]).render is RenderMode.POLYGONS` (FR-004);
  - the three existing `parse_args` tests stay unchanged and pass (FR-010).
- [X] T012 [P] [US2] Add integration tests in `tests/integration/test_main_window.py`: `MainWindow(render_mode=RenderMode.POLYGONS)` and `MainWindow()` each, after `open_paths(...)`, show Polygons in the selector, `Render: Polygons` in the status bar, and a polygon frame (`geometry` column) (SC-003).

### Implementation for User Story 2

- [X] T013 [US2] Make T011–T012 pass. No new code is expected beyond T009–T010. If anything is needed, keep it in `src/uxview/__main__.py` or `src/uxview/app.py`, and record why in the PR.

**Checkpoint**: The default and explicit Polygons launches are unchanged.

---

## Phase 5: User Story 3 - Choose the mode before opening a file (Priority: P3)

**Goal**: `uxview --render points` with no files shows Points in the empty window; the first dataset opened from the File menu draws as points.

**Independent Test**: Launch with `--render points` and no files, then open a dataset from File → Open. It draws as points.

### Tests for User Story 3 ⚠️

- [X] T014 [US3] Add integration tests in `tests/integration/test_main_window.py`:
  - `MainWindow(render_mode=RenderMode.POINTS)` with no dataset: the selector shows Points, `_current_frame is None`, and nothing has been drawn;
  - then `window.open_paths([grid_path, multi_var_multi_time_data_path])` draws a point frame, and the status bar shows `Render: Points` (FR-003);
  - a dataset that fails to open (`invalid_dataset_path`, with `QMessageBox.critical` patched as in `_no_op_critical`) leaves the mode on Points for the next open (spec Edge Cases).

### Implementation for User Story 3

- [X] T015 [US3] Make T014 pass. This is covered by T005 and T010, since `open_paths()` already uses `_current_render_mode`. If a gap appears, fix it in `src/uxview/main_window.py` only.

**Checkpoint**: Starting with no files honors the mode.

---

## Phase 6: User Story 4 - Mistyped mode (Priority: P3)

**Goal**: A bad or missing value gives a clear message listing the accepted values, exit status 2, no window, and a reply within 1 s. The help text documents the option.

**Independent Test**: `uxview --render pointz` prints the error with the accepted values in under a second, exits 2, and opens no window.

### Tests for User Story 4 ⚠️

- [X] T016 [P] [US4] Add failing tests in `tests/unit/test_cli.py`, using `capsys` and `pytest.raises(SystemExit)`:
  - `parse_args(["--render", "pointz"])` exits with code 2, and stderr contains `pointz`, `points` and `polygons`;
  - `parse_args(["--render"])` exits with code 2, and stderr contains `expected one argument`;
  - `parse_args(["--help"])` exits with code 0, and stdout contains `--render`, `points`, `polygons` and `polygons` as the default (FR-009).
- [X] T017 [P] [US4] Add `tests/integration/test_cli_errors.py` (new):
  - run `[sys.executable, "-m", "uxview", "--render", "pointz"]` with `subprocess.run(..., capture_output=True, text=True, timeout=30, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})`;
  - assert return code 2, and that stderr contains `invalid choice` and both accepted values;
  - in a second subprocess, run `import sys, uxview.__main__; print("uxview.app" in sys.modules)` and assert `False`. This is the **main, reliable check** for SC-004: Qt and uxarray aren't loaded before parsing (research.md §3);
  - also assert the first subprocess's elapsed time is under 1.0 s (SC-004). Wall-clock time can vary on a slow or loaded CI machine, so the test's docstring says a timing-only failure should be re-run before being treated as a regression. The `sys.modules` assertion is what guards against the slow import coming back.

### Implementation for User Story 4

- [X] T018 [US4] In `src/uxview/__main__.py`, move `from uxview.app import run` from the module top into `main()`, after `parse_args()`. Keep only `RenderMode` and `DEFAULT_RENDER_MODE` from `uxview.render.models` at module level. Depends on T009.

**Checkpoint**: Argument errors are fast and clear; T016–T017 pass.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Docs, quality gates, after-numbers, and the manual pass.

- [X] T019 [P] Update `README.md`:
  - in the Usage section, add `uxview --render points grid.nc data.nc` with a one-line note on when to use each mode;
  - in the features list, mention that the Render selector's starting mode can be set with `--render` (FR-009).
- [X] T020 Run `ruff check .` and `mypy src` with zero errors (constitution I).
- [X] T021 Run `pytest` and `pytest -m slow` with all tests passing (constitution II).
- [X] T022 Add "After" numbers to `specs/003-startup-render-option/benchmarks.md`, measured as in T001:
  - time to first plot per starting mode at ~1M cells;
  - `--render pointz` wall time.

  Copy both before/after tables into the PR description (constitution IV).
- [X] T023 Do the manual pass in `specs/003-startup-render-option/quickstart.md` (steps 1–7, plus the speed check) in the running desktop app. Record the results under a "Manual verification" heading in `specs/003-startup-render-option/benchmarks.md` (constitution III).

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (T001)**: first, on unchanged code. It records the "before" numbers.
- **Foundational (T002–T005)**: after Setup. It blocks all stories.
- **US1 (T006–T010)**: after Foundational.
- **US2 (T011–T013)**: after US1's T009–T010, since it uses the same parser and `run()` wiring; its tests can be written earlier.
- **US3 (T014–T015)**: after Foundational only, since it doesn't touch the CLI.
- **US4 (T016–T018)**: after T009, since it edits the same parser in `__main__.py`.
- **Polish (T019–T023)**: after all stories.

### Within Each Story

Tests are written and seen to fail, then the implementation follows, then the checkpoint.

### Same-file Ordering

Tasks that touch the same file run in this order:

| File | Task order |
|---|---|
| `src/uxview/__main__.py` | T009 → T018 |
| `tests/unit/test_cli.py` | T006 → T011 → T016 |
| `tests/integration/test_main_window.py` | T003 → T007 → T012 → T014 |

### Parallel Opportunities

- T002 and T003 (different test files).
- T006, T007 and T008 (`test_cli.py`, `test_main_window.py` and `test_raster_benchmark.py`).
- US3 (T014–T015) can proceed alongside US1 once Foundational is done.
- T016 and T017 (`test_cli.py` and the new `test_cli_errors.py`).
- T019 (README) alongside T020–T022.

---

## Parallel Example: User Story 1

```bash
# The three US1 test tasks touch different files and can be written together:
Task: "T006 parse_args/main() tests for --render points in tests/unit/test_cli.py"
Task: "T007 MainWindow(render_mode=POINTS) startup tests in tests/integration/test_main_window.py"
Task: "T008 slow time-to-first-plot benchmark in tests/unit/test_raster_benchmark.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. T001 (baseline numbers).
2. T002–T005 (window can start in a mode).
3. T006–T010 (US1). **Stop and validate**: `uxview --render points` on a ≥1M-cell dataset draws points first, at least 2× faster.

That alone delivers the feature's main value: skipping the slow polygon render at startup.

### Incremental Delivery

1. MVP (US1).
2. Add US2 (explicit Polygons and an unchanged default).
3. Add US3 (no files).
4. Add US4 (fast, clear errors and help).
5. Polish: docs, gates, after-numbers, manual pass, then the PR.

---

## Notes

- [P] tasks touch different files and don't depend on each other.
- Confirm each new test fails before writing the code it covers.
- Don't commit to `main`. Work on `003-startup-render-option`, and commit only when asked.
- Keep the startup path for the default (no option) byte-for-byte unchanged in behavior (FR-010, SC-003).
