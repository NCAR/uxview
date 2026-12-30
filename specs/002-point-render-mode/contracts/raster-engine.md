# Contract: Raster Engine, point-mode additions (`render/raster.py`, `render/points.py`)

This contract adds to `specs/001-uxarray-grid-viewer/contracts/raster-engine.md`. Everything
in that contract still holds for `RenderMode.POLYGONS`.

## `build_cell_centers(dataset: Dataset, projection: str) -> CellCenters` (new, `render/points.py`)

**MAIN-THREAD ONLY**: it calls cartopy/PROJ `transform_points` (research.md §5).

**Behavior**:
1. `keep = True` for every cell, then `False` for each index in
   `dataset.uxds.uxgrid.antimeridian_face_indices`.
2. Project `uxgrid.node_lon` / `node_lat`. Set `keep = False` for every cell with any valid
   corner (`face_node_connectivity >= 0`) that projects to NaN.
3. Project `uxgrid.face_lon[keep]` / `face_lat[keep]` and return them as `x`, `y`.

**Guarantees** (each one checked by a contract test, for every name in `COMMON_PROJECTIONS`):
- The set `np.flatnonzero(keep)` equals the set of cells present in
  `UxDataArray.to_geodataframe(periodic_elements="exclude", projection=...)` for the same
  grid. That cell set comes from the unique values of a variable whose values are the cell
  indices (FR-003).
- `x` and `y` are all finite.

## `build_point_frame(dataset, variable, time_step, centers: CellCenters) -> pandas.DataFrame` (new)

Selects the (variable, time step) slice exactly as `build_geodataframe()` does. It returns
`DataFrame({"x": centers.x, "y": centers.y, variable.name: values[centers.keep]})`. It does
no projection work, so it is cheap. Thread-safety is not required: it is called on the
main thread.

## `aggregate_and_shade(frame, render_mode, variable_name, colormap, x_range, y_range, plot_width, plot_height)` (changed)

- **Signature**: adds the `render_mode: RenderMode` parameter. `geodataframe` is renamed to
  `frame`.
- `POLYGONS`: runs `canvas.polygons(frame, geometry="geometry", agg=ds.mean(variable_name))`.
  This is the 001 code path. Its output MUST be pixel-identical to the output before this
  feature (SC-004).
- `POINTS`: runs `canvas.points(frame, "x", "y", agg=ds.mean(variable_name))`, with no
  spreading. One cell center fills exactly one pixel (FR-003).
- Shading, the value range and the QImage conversion are shared by both modes and
  unchanged. The function remains safe to run on a background thread in both modes.
- **Errors**: it MUST NOT raise for an empty frame (for example, a view zoomed outside every
  cell) or for a frame that is all NaN. It returns a blank image with a NaN value range,
  as in 001.

## `full_extent(dataset, projection, render_mode=RenderMode.POLYGONS, centers=None)` (changed)

- `POLYGONS`: unchanged (polygon `total_bounds`).
- `POINTS`: the min/max of `centers.x` / `centers.y` (research.md §6). It does not build
  polygons.

## `rasterize(request: RasterRequest)` (changed)

Builds the frame that matches `request.render_mode` and calls `aggregate_and_shade`.
`render_mode` defaults to `POLYGONS`, so existing callers and tests are unaffected.

## `RasterEngine.submit(ZoomRasterRequest)` (unchanged behavior)

Forwards `request.render_mode` and `request.frame` to `aggregate_and_shade` on its
background thread. The generation-counter rule for discarding stale results is unchanged.

## Performance contract

The benchmark tests MUST show all of the following on a grid of about 1 million cells:
- Switching to points (centers + frame + aggregate, centers not cached) completes within
  2 s (SC-001).
- A point-mode variable or time-step change, with centers cached, completes in at most half
  the time the polygon path takes for the same change (SC-002).
- Point re-aggregation is no slower than polygon re-aggregation (SC-003).

These numbers go in the PR description, as the constitution's Performance Requirements
principle requires.
