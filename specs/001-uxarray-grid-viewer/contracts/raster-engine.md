# Contract: Raster Engine (`render/raster.py`, `render/qimage.py`)

Internal module contract for the rendering pipeline described in research.md §2.

## `rasterize(request: RasterRequest) -> RasterResult`

**Input**: a `RasterRequest` (data-model.md) — dataset, variable, time step, view
extent, and target pixel dimensions.

**Behavior** (research.md §2, non-negotiable ordering):
1. Select the `(variable, time_step)` slice from `request.dataset.uxds` and call
   `.to_geodataframe()`.
2. Build a `datashader.Canvas` sized to `request.plot_width` × `request.plot_height`
   with `x_range`/`y_range` from the request, and aggregate via `Canvas.polygons(...)`.
3. Shade the aggregation with `datashader.transfer_functions.shade()`.
4. Convert to `QImage` via `render/qimage.py` (no HoloViews/Bokeh object at any step).

**Output**: `RasterResult` (data-model.md) whose `x_range`/`y_range`/pixel dimensions
match the request — the caller (research.md §4) uses this to discard stale results
from superseded requests (a newer pan/zoom happened before an older aggregation
finished).

**Errors**: MUST NOT raise for the edge cases the spec calls out (missing/fill values
in some faces, a fully out-of-bounds zoom that yields zero visible faces) — instead
returns a `RasterResult` representing an empty/blank aggregation. Only dataset-level
errors are `DatasetLoadError`'s responsibility (see `dataset-loader.md`); this
function assumes it already has a valid `Dataset`.

**Performance contract**: this is the function the constitution's Performance
Requirements principle requires to be benchmarked before merge. Target: completes well
under 1 second for typical dataset sizes at typical viewport pixel dimensions (research.md §4),
and within the 3-second budget of SC-002 even for larger datasets.

## `to_qimage(pil_image: PIL.Image.Image) -> QImage`

Pure conversion, no I/O: wraps the PIL image's RGBA buffer in a `QImage` without a copy
where possible. MUST preserve pixel dimensions exactly (no implicit scaling) — any
resizing is the caller's responsibility via `RasterRequest.plot_width/plot_height`.
