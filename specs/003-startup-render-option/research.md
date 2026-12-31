# Research: Choose the Render Mode at Startup

All findings below were checked against the code on `main` (`964493f`) on 2026-12-31.

## 1. How the first plot avoids the other mode

**Decision**: Give the starting mode to `MainWindow` when it is constructed
(`MainWindow(render_mode=...)`), which passes it to `RenderModeSelector` as its initial
value. `app.run()` does this before `open_paths()`, so the first render already uses the
chosen mode.

**Rationale**:
- Before a dataset is open, a render-mode change only records the mode; nothing is
  drawn (`MainWindow._on_render_mode_changed`). So setting the mode before the dataset
  opens costs nothing.
- In Points, `open_paths()` takes the full extent from the cell centers
  (`_full_extent()`'s POINTS branch) and builds a point frame. It never builds a
  polygon geodataframe.
- A prototype on 1,036,800 cells (`tests.data.grids.make_global_dataset(0.25)`) set the
  mode before opening:

  | Start in | First plot | Polygon geodataframe builds | Polygon extent calls | Selector / status bar |
  |---|---|---|---|---|
  | Points | 0.60 s | 0 | 0 | Points / `Render: Points` |
  | Polygons | 3.80 s | 1 | 1 | Polygons / `Render: Polygons` |

  That is 6.3× faster to the first plot in Points, which meets SC-001 (≥ 2×) and
  SC-002 (no polygon plot first).
- Using a constructor argument, rather than setting the combo box after the window is
  built, means the selector is right from its first paint. It also means no
  `selection_changed` signal fires during startup.

**Alternatives considered**:
- *Set the selector after construction* (`window._render_mode_selector._combo.setCurrentText(...)`).
  This works (the prototype used it) but reaches into a private widget and fires a
  change signal at startup. Rejected in favor of an explicit argument.
- *Switch the mode after opening the files.* This would draw polygons first, which is
  exactly the slow step the feature exists to avoid (FR-002). Rejected.

## 2. Parsing: option name, letter case, position, repeats

**Decision**: `--render {points,polygons}`, using `argparse` with `type=str.lower` and
`choices=("points", "polygons")`, default `polygons`, parsed with
`parse_intermixed_args`. No short form.

**Rationale** (behavior checked with argparse on Python 3.12):

| Command line | `parse_args` | `parse_intermixed_args` |
|---|---|---|
| `a.nc --render Points` | files=[a.nc], points | same |
| `--render POLYGONS a.nc b.nc` | files=[a.nc, b.nc], polygons | same |
| `a.nc --render points b.nc` | **error: unrecognized arguments: b.nc** | files=[a.nc, b.nc], points |
| `--render points --render polygons` | polygons (last wins) | same |

- `type=str.lower` runs before the `choices` check, so any letter case is accepted (FR-007).
- `parse_intermixed_args` is needed for the option to work between file names, for
  example `uxview grid.nc --render points data.nc` (spec Edge Cases: before or after
  the file names).
- argparse already reports a bad or missing value with the accepted values and exits
  with status 2. Examples: `invalid choice: 'pointz' (choose from points, polygons)`
  and `expected one argument` (FR-008).
- The name matches the window's "Render:" label. With no short form, no single letter
  is taken up for a rarely typed option.

**Alternatives considered**:
- `--mode` or `--renderer`. These are less clear, or don't match the UI label.
- A `-r` short form. This can be added later if wanted; it isn't needed now.
- `click` or `typer`. These would add a dependency for one option; the project uses
  argparse.

## 3. Reporting a bad value within 1 second (SC-004)

**Decision**: In `__main__.py`, import `uxview.app` (and with it Qt, uxarray and
datashader) inside `main()`, *after* parsing. `parse_args()` imports only
`uxview.render.models` for `RenderMode`.

**Rationale**:
- Today `__main__.py` imports `uxview.app` at module level, which costs about 2.1 s.
  `uxview --render pointz` currently takes 3.3 s before printing anything. That is
  measured with the option missing, so argparse rejects it, but the cost is the same.
- `uxview.render.models` imports in 13 ms.
- With the deferred import, argument errors come back in well under a second, and
  no window is created (FR-008, SC-004).

**Alternatives considered**:
- *Keep the top-level import.* This fails SC-004.
- *Accept plain strings in the parser and map them to `RenderMode` later.* This works,
  but the parser is the natural place to return the typed value, and the models
  module is cheap to import.

## 4. Mapping option values to `RenderMode`

**Decision**: Map the lower-case option value to the enum with a small table:
`{"points": RenderMode.POINTS, "polygons": RenderMode.POLYGONS}`.
`parse_args()` returns a `RenderMode` in `args.render`.

**Rationale**: `RenderMode` values are display strings ("Points", "Polygons").
An explicit table means the option values don't depend on how the UI capitalizes
labels. Its keys are also the parser's `choices`, so the two can't drift apart.

## 5. Performance and memory

- **Polygons** (the default, and `--render polygons`): the startup path is unchanged.
  No new work is added.
- **Points**: the first plot is the existing point-mode path from feature 002. The
  cached cell centers take about 17.6 MB at 1M cells (feature 002 benchmarks.md). No
  polygon geodataframe is built, so starting in Points uses *less* memory than
  starting in Polygons does today.
- **Benchmark to include in the PR**: time to first plot at about 1M cells for each
  starting mode, measured as in §1.
