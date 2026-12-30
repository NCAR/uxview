# Data Model: UXarray Unstructured Grid Viewer

This model translates the spec's Key Entities into concrete in-application objects.
It describes shape and behavior, not storage — nothing here is persisted beyond the
running application's lifetime (see plan.md Technical Context: Storage = N/A).

## Dataset

Represents an opened unstructured-grid data source (spec: "Dataset").

| Field | Type | Notes |
|---|---|---|
| `source_paths` | `list[Path]` | One path (combined grid+data) or a grid path + one/more data paths (research.md §3) |
| `label` | `str` | Display identity shown to the researcher (derived from `source_paths`) |
| `uxds` | `uxarray.UxDataset` | The underlying opened UXarray dataset |
| `variables` | `list[Variable]` | Plottable (face-centered, spatial) variables discovered on open |
| `time_steps` | `list[TimeStep]` | Available time steps discovered on open; length ≥ 1 |

**Validation rules**:
- Opening MUST fail with a reportable error (not an exception surfaced raw to the UI)
  if the file(s) cannot be parsed as a supported unstructured-grid convention (FR-008).
- `variables` MUST exclude variables not defined on the grid's faces/spatial dimension
  (Edge Case: non-spatial/scalar variable is not offered for plotting).
- A `Dataset` with exactly one `TimeStep` is valid; UI MUST reflect this rather than
  showing an empty/broken time-step control (Acceptance Scenario, User Story 2 #3).

**State transitions**: `Dataset` is immutable once constructed by `open_dataset()`.
Opening a new dataset constructs a new `Dataset` and replaces the previous one in
`main_window.py`'s state — it does not mutate the prior instance (Acceptance Scenario,
User Story 1 #2).

## Variable

A named, plottable quantity defined on the dataset's grid faces (spec: "Variable").

| Field | Type | Notes |
|---|---|---|
| `name` | `str` | Variable identifier as defined in the source file |
| `display_name` | `str` | Human-readable label for the variable widget (falls back to `name`) |
| `has_time_dimension` | `bool` | Whether this variable varies across `TimeStep`s |
| `value_range` | `tuple[float, float] \| None` | Optional precomputed min/max for colormap scaling; may be `None` until first rasterized |

## TimeStep

A single point along the dataset's time dimension (spec: "Time Step").

| Field | Type | Notes |
|---|---|---|
| `index` | `int` | Position in the dataset's time dimension |
| `label` | `str` | Human-readable representation (e.g., ISO timestamp) for the time-step widget |

## RasterRequest

Internal value object: one unit of "please rasterize this" work, constructed whenever
the selected variable, time step, or view extent changes.

| Field | Type | Notes |
|---|---|---|
| `dataset` | `Dataset` | Source dataset |
| `variable` | `Variable` | Selected variable |
| `time_step` | `TimeStep` | Selected time step |
| `x_range` | `tuple[float, float]` | Current view extent, data space |
| `y_range` | `tuple[float, float]` | Current view extent, data space |
| `plot_width` | `int` | Current viewport width in pixels |
| `plot_height` | `int` | Current viewport height in pixels |

## RasterResult

Output of the rendering pipeline (research.md §2), consumed by `plot_view.py`.

| Field | Type | Notes |
|---|---|---|
| `image` | `QImage` | Ready to display in the `QGraphicsView` |
| `value_range` | `tuple[float, float]` | Data min/max actually present in this aggregation, for a future colormap/legend (out of scope this feature, but the field exists so FR-009's extensibility requirement holds) |
| `x_range` / `y_range` | `tuple[float, float]` | Echoes the request's extent, so the view can confirm the result still matches the current viewport before displaying it (guards against a stale in-flight aggregation overwriting a newer one) |

## Plot View (UI state)

The current on-screen rendering state (spec: "Plot View"), owned by `main_window.py`.

| Field | Type | Notes |
|---|---|---|
| `current_dataset` | `Dataset \| None` | `None` before any dataset is opened |
| `selected_variable` | `Variable \| None` | |
| `selected_time_step` | `TimeStep \| None` | |
| `view_extent` | `tuple[x_range, y_range]` | Preserved across variable/time-step changes (FR-007) |

**Relationships**: `Dataset` 1—* `Variable`, `Dataset` 1—* `TimeStep`. `RasterRequest`
references exactly one `Dataset`, `Variable`, and `TimeStep`. `Plot View` holds at most
one `Dataset` at a time and the currently selected `Variable`/`TimeStep` from it.
