# Data Model: Point Rendering Mode

**Feature**: [spec.md](./spec.md) | **Research**: [research.md](./research.md)

This feature adds to the entities in `specs/001-uxarray-grid-viewer/data-model.md` and leaves
the existing ones unchanged.

## RenderMode (new; `render/models.py`)

An enumeration of how cell values are drawn.

| Value | Label shown | Meaning |
|---|---|---|
| `POLYGONS` | "Polygons" | Each cell is drawn as a filled shape. This is the 001 behavior. **Default.** |
| `POINTS` | "Points" | Each kept cell is drawn as a single one-pixel point at its center. |

- `DEFAULT_RENDER_MODE = RenderMode.POLYGONS` (FR-002).
- There is one current value per `MainWindow`, held for the whole session and never saved
  (spec Assumptions).
- State changes: the researcher picks either value at any time, with or without a dataset
  open. The value never changes unless the researcher changes it (FR-005).

## CellCenters (new; `render/points.py`)

The projected cell-center positions for one dataset grid under one projection. It is built
on the main thread and is read-only afterwards.

| Field | Type | Description |
|---|---|---|
| `projection` | `str` | The registered projection name these positions were built for. |
| `keep` | `np.ndarray[bool]`, shape `(n_face,)` | True for exactly the cells polygon mode draws (research.md §2). |
| `x`, `y` | `np.ndarray[float64]`, shape `(keep.sum(),)` | Projected center coordinates of the kept cells, in the same coordinate space as the polygon geodataframe. |

**Validation rules**:
- `x` and `y` are finite and have the same length (research.md §2 confirms this for every
  registered projection; a contract test enforces it).
- The set `np.flatnonzero(keep)` equals the set of cells in polygon mode's geodataframe for
  the same grid and projection (FR-003).

**Lifetime**: `MainWindow` caches one `CellCenters`. It is rebuilt only when the dataset or
the projection changes. Variable, time-step, colormap and render-mode changes reuse it
(research.md §4).

## Point frame (new; produced by `render/points.py`)

The point-mode equivalent of the polygon geodataframe: a `pandas.DataFrame` with columns
`x`, `y` and `<variable name>`, one row per kept cell. It is built from a `CellCenters` plus
one (variable, time step) slice (`values[keep]`). NaN values are kept in the frame, and
`ds.mean` skips them.

## ZoomRasterRequest (changed; `render/models.py`)

| Field | Change |
|---|---|
| `geodataframe: Any` | **Renamed** to `frame: Any`. It holds either the polygon geodataframe or the point frame. |
| `render_mode: RenderMode` | **Added.** It tells `aggregate_and_shade()` which datashader aggregation to run. |

All other fields are unchanged. `RasterRequest` gains a `render_mode: RenderMode` field with
the default `POLYGONS`, so existing callers keep their current behavior.

## RasterResult (unchanged)

`value_range` is computed from the aggregate in both modes, which satisfies FR-007.
