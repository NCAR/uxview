# Contract: Render Mode Selector and window wiring (`widgets/render_mode_selector.py`, `main_window.py`)

## `RenderModeSelector(QWidget)` (new)

Built the same way as `ProjectionSelector`: a `QLabel("Render:")` plus a `QComboBox`, in a
zero-margin `QHBoxLayout` (FR-008).

- **Items**: "Polygons" and "Points", in that order. Exactly two (FR-001).
- **Initial selection**: "Polygons" (`DEFAULT_RENDER_MODE`, FR-002).
- **Signal**: `selection_changed(RenderMode)`, emitted only when the user changes the
  selection.
- **Accessor**: `current_render_mode() -> RenderMode`.
- **Keyboard**: it is reachable with Tab, and arrow keys change the selection (standard
  `QComboBox` behavior, FR-008).
- **Placement**: it sits in the main window's controls row, right after the
  `ProjectionSelector` and before the stretch.

## `MainWindow` behavior

| Event | Point-mode behavior |
|---|---|
| Render mode changed, no dataset open | Store the mode only. The next opened dataset draws in it (Edge Cases). |
| Render mode changed, dataset open | Redraw the current variable and time step in the new mode **at the current extent** (FR-004, FR-006). |
| Dataset opened | Build centers if in point mode, then draw at that mode's full extent (FR-005). |
| Variable or time step changed | Reuse the cached centers. Rebuild only the point frame (FR-005, SC-002). |
| Colormap changed | Redraw in the current mode at the current extent (FR-005). |
| Projection changed | Rebuild the centers for the new projection, then reset to the full extent (FR-005; the existing 001 rule). |
| Pan / zoom | Submit `ZoomRasterRequest(frame=current frame, render_mode=current mode, ...)` (FR-005, SC-003). |

- **Status bar** (FR-009): `"Variable: <name> | Time: <label> | Render: <Polygons|Points>"`.
- **Cache invalidation**: the cached `CellCenters` is dropped when a new dataset is opened
  or the projection changes. Nothing else drops it.
