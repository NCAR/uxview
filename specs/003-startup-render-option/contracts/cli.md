# Contract: `uxview` command line and startup wiring

## Command line (`src/uxview/__main__.py`)

```text
usage: uxview [-h] [--render {points,polygons}] [FILES ...]

positional arguments:
  FILES                 dataset file(s) to open on startup

options:
  --render {points,polygons}
                        how cells are drawn at startup: "polygons" fills each
                        cell (best for coarse grids), "points" draws one pixel
                        per cell center (much faster on very large grids).
                        Can be changed later in the window. Default: polygons
```

| Input | Result |
|---|---|
| no `--render` | starts in Polygons, unchanged from today (FR-004, FR-010) |
| `--render points` / `--render polygons` | starts in that mode (FR-001) |
| any letter case, e.g. `--render POINTS` | accepted (FR-007) |
| option before, between or after FILES | accepted (`parse_intermixed_args`, research.md §2) |
| `--render` given more than once | the last one wins |
| `--render pointz` | stderr: `uxview: error: argument --render: invalid choice: 'pointz' (choose from points, polygons)`; exit status 2; no window (FR-008) |
| `--render` with no value | stderr: `uxview: error: argument --render: expected one argument`; exit status 2; no window (FR-008) |
| `-h` / `--help` | prints the usage above (FR-009) |

**Timing**: argument errors are reported in under 1 s. `uxview.app`, and with it Qt,
uxarray and datashader, is imported only after parsing succeeds (SC-004,
research.md §3).

## `parse_args(argv: list[str]) -> argparse.Namespace`

- `args.files: list[Path]`: unchanged.
- `args.render: RenderMode`: new. `RenderMode.POLYGONS` when the option is absent.

## `run(argv=None, files=None, render_mode=DEFAULT_RENDER_MODE) -> int` (`src/uxview/app.py`)

- New keyword argument `render_mode`. Existing callers are unaffected.
- Builds `MainWindow(render_mode=render_mode)`, then shows it, then opens `files` as
  today. The first plot therefore uses `render_mode` (FR-002).

## `MainWindow(render_mode: RenderMode = DEFAULT_RENDER_MODE)` (`src/uxview/main_window.py`)

- Sets `_current_render_mode` and the selector's initial value from `render_mode`.
- With no dataset open, nothing is drawn. The first `open_paths()` draws in
  `render_mode` (FR-003).
- From then on, behavior is exactly feature 002's
  (`specs/002-point-render-mode/contracts/render-mode-selector.md`) (FR-006).

## `RenderModeSelector(parent=None, initial: RenderMode = DEFAULT_RENDER_MODE)` (`src/uxview/widgets/render_mode_selector.py`)

- New keyword argument `initial`: the combo box starts on that mode.
- `selection_changed` is still emitted only for changes after construction. Setting
  the initial value emits nothing.
