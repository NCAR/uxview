# Contract: Plot View Widget (`widgets/plot_view.py`)

UI contract for the interactive `QGraphicsView` subclass that displays the current
raster and drives re-aggregation on user interaction.

## Signals emitted

- `viewport_changed(x_range: tuple[float, float], y_range: tuple[float, float], plot_width: int, plot_height: int)`
  — emitted after a wheel-zoom (FR-006) or pan completes. `main_window.py` listens for
  this and constructs a new `RasterRequest`.

## Slots / inputs

- `display_result(result: RasterResult)` — called by `main_window.py` once rasterization
  finishes; the widget MUST verify `result.x_range`/`y_range`/pixel dimensions still
  match its current viewport before replacing the displayed image (stale-result guard,
  see `raster-engine.md`), otherwise silently discard it.

## Interaction behavior (from spec + research.md §4)

- Mouse wheel / trackpad scroll zooms in/out **centered on the current cursor
  position** (FR-006) — the data-space point under the cursor before the zoom MUST
  remain under the cursor after the zoom.
- Click-and-drag pans the view.
- Changing the selected variable or time step (driven by `variable_selector.py` /
  `timestep_selector.py`, not this widget) MUST NOT reset `view_extent` — this widget's
  current extent is the source of truth passed into the next `RasterRequest` (FR-007).
- The widget MUST always show which variable and time step are currently displayed
  (FR-010) — this is presented via `main_window.py` (e.g., a status bar or title label
  reading the widget), not encoded into the image itself.

## Out of scope for this contract

Map projection, colormap selection, and metadata display are explicitly deferred
(spec Assumptions) — this widget's contract intentionally has no projection- or
colormap-related surface yet; FR-009 requires that adding them later not require
redesigning this contract's signals/slots.
