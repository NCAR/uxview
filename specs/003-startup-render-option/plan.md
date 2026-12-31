# Implementation Plan: Choose the Render Mode at Startup

**Branch**: `003-startup-render-option` | **Date**: 2026-12-31 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/003-startup-render-option/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Add `--render {points,polygons}` (default `polygons`, any letter case) to the `uxview`
command line. The parsed `RenderMode` is passed from `__main__.main()` to
`app.run(render_mode=...)`, then to `MainWindow(render_mode=...)`, and on to
`RenderModeSelector(initial=...)`. So the window starts in that mode *before* any files
are opened, and the first plot never goes through the other mode.

On 1,036,800 cells the research prototype measured:
- starting in Points: first plot in 0.60 s, with no polygon geodataframe built;
- starting in Polygons: 3.80 s.

That is 6.3× faster, against the spec's 2× target (research.md §1).

Two parser details came out of the research:
- Parsing uses `parse_intermixed_args`, so the option also works between file names.
- `uxview.app` is imported only after parsing, so a bad value is reported in under a
  second instead of today's 3.3 s (research.md §2–3).

## Technical Context

**Language/Version**: Python 3.12+ (`requires-python >=3.12` since #2)

**Primary Dependencies**: unchanged: argparse (stdlib), PySide6, and the existing render
stack. **No new dependencies.**

**Storage**: N/A. The option sets the mode for one launch only (spec Assumptions).

**Testing**: pytest and pytest-qt. Unit tests for `parse_args`. Integration tests that
build `MainWindow(render_mode=...)` and open the conftest datasets. A subprocess test for
the error exit, its message and its timing. A slow benchmark for time to first plot per
mode.

**Target Platform**: Cross-platform desktop (Windows, macOS, Linux) through PySide6

**Project Type**: Single desktop-app project (`src/uxview/`)

**Performance Goals**:
- SC-001: first plot at least 2× sooner in Points than in Polygons at 1M cells or more
  (prototype: 6.3×).
- SC-004: argument errors are reported within 1 s.

**Constraints**:
- No change to behavior without the option (FR-004, FR-010, SC-003).
- The option sets only the initial mode (FR-006).
- cartopy/PROJ work stays on the main thread (unchanged; nothing new runs off it).

**Scale/Scope**:
- 4 small user stories.
- About 5 source files touched: `__main__.py`, `app.py`, `main_window.py`,
  `widgets/render_mode_selector.py` and `README.md`.
- No new memory cost. Starting in Points skips the polygon build, so it uses less
  memory than starting in Polygons does today.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|---|---|---|
| I. Code Quality | Small, single-purpose changes to existing functions. No new abstractions. Must pass ruff and mypy with zero errors. | Pass |
| II. Testing Standards | Unit tests for parsing (values, case, position, repeats, errors). Integration tests that the first plot is drawn in the chosen mode, without a polygon build, with and without files. A subprocess test for the error exit and its timing. Existing CLI tests kept. | Pass |
| III. UX Consistency | The option name matches the window's "Render:" label. Help text explains when each mode suits. argparse's standard error format. The manual pass is in quickstart.md (7 steps). | Pass (manual pass is a merge gate) |
| IV. Performance | Before/after time to first plot per mode at about 1M cells, plus argument-error latency. Prototype numbers are recorded in research.md; final numbers go in the PR. No regression to the default path, which is unchanged. Memory considered (research.md §5). | Pass |
| Quality gates / workflow | Work happens on branch `003-startup-render-option`; no direct commits to `main`; PR review. | Pass |

**Post-design re-check (after Phase 1)**: still passes. The contracts add only keyword
arguments with defaults, so existing callers and tests are unaffected. No complexity
needs justifying.

## Project Structure

### Documentation (this feature)

```text
specs/003-startup-render-option/
├── plan.md              # This file
├── research.md          # Phase 0: startup path, parser behavior, import timing, prototype numbers
├── data-model.md        # Phase 1: RenderMode (existing) + the --render input
├── quickstart.md        # Phase 1: automated checks, 7-step manual pass, speed check
├── contracts/
│   └── cli.md           # Phase 1: command line, parse_args, run, MainWindow, RenderModeSelector
├── checklists/
│   └── requirements.md  # spec quality checklist (16/16)
└── tasks.md             # Phase 2 (/speckit-tasks; not created here)
```

### Source Code (repository root)

```text
src/uxview/
├── __main__.py                     # --render option; parse_intermixed_args; import uxview.app after parsing
├── app.py                          # run(..., render_mode=DEFAULT_RENDER_MODE) → MainWindow(render_mode=...)
├── main_window.py                  # MainWindow(render_mode=...) sets the initial mode and the selector
└── widgets/
    └── render_mode_selector.py     # RenderModeSelector(initial=...)

tests/
├── unit/
│   ├── test_cli.py                 # extend: --render values, case, position, repeats, default, errors
│   └── test_raster_benchmark.py    # extend (slow): time to first plot per starting mode at ~1M cells
└── integration/
    ├── test_main_window.py         # extend: MainWindow(render_mode=POINTS) with/without files; no polygon build
    └── test_cli_errors.py          # new: subprocess `python -m uxview --render pointz` → exit 2, message, < 1 s

README.md                           # Usage: --render example and when to use each mode
```

**Structure Decision**: The existing single-project layout from features 001 and 002.
All changes are edits to existing modules, plus one new test file.

## Complexity Tracking

| Deviation | Why | Until |
|---|---|---|
| Quality Gates: "the automated test suite passes **in CI**" is not met | NCAR has disabled GitHub Actions at the organization level, so no CI can run. The CI workflow is ready in PR #8. Decided by the project owner on 2026-12-31. | NCAR allows Actions for this repo and PR #8 merges |

Until then, this PR's description must state the deviation and include the results of a full local run on its final commit: `ruff check .`, `mypy src`, `pytest`, and `pytest -m slow`.
