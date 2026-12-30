# Research: Point Rendering Mode

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

All findings below were checked against the installed uxarray 2026.7.0 and measured with a
prototype script on this machine (macOS, Apple Silicon). The prototype grid was a global
0.25° lon/lat grid with 1,036,800 cells, drawn at 1000×600 pixels.

## 1. Where point positions come from

**Decision**: Use the grid's own cell centers, `uxgrid.face_lon` / `uxgrid.face_lat`
(degrees). Project them with the same cartopy projection the polygon path uses
(`projection.transform_points(ccrs.PlateCarree(), lon, lat)`).

**Rationale**: Every opened dataset already has these. They are read from the file when it
provides them (for example MPAS `lonCell`/`latCell`), and uxarray computes them from the
cell corners otherwise. That satisfies the spec's assumption that cell centers need no extra
input. Projecting about 1 million centers takes about 0.1 s.

**Alternatives considered**:
- *Centroids of the projected polygons*: this needs the full polygon build first, which is
  the slow step that point mode exists to avoid.
- *`UxDataArray.plot.points(rasterize=True)`*: the user rejected this. It also returns a
  HoloViews object, which contradicts 001 research.md §2.

## 2. Showing exactly the cells polygon mode shows (FR-003, Clarification Q2)

**Decision**: Build a per-cell "keep" mask that copies polygon mode's own exclusion rules:

1. Drop every cell in `uxgrid.antimeridian_face_indices`. These are the cells with an edge
   that crosses the ±180° line, which are what `periodic_elements="exclude"` removes.
2. Project the grid's corner points (nodes), then drop every cell with any corner that
   projects to NaN. uxarray drops the same cells from the projected polygon table (its
   `non_nan_polygon_indices`). In practice this happens only on the far side of the globe
   in Orthographic.

**Rationale**: For each of the 7 registered projections, the prototype compared the set of
cells polygon mode keeps (the unique values in the uxarray geodataframe) with this mask. The
two sets were **identical** in every case:
- 2,556 of 2,592 cells kept on a 5° test grid, and 1,296 in Orthographic.
- 1,036,080 of 1,036,800 cells kept at 0.25°, and 518,400 in Orthographic.

No cell center that the mask keeps projected to a non-finite value.

**Constraint this relies on**: `Grid.antimeridian_face_indices` is computed relative to
longitude 0. uxarray shifts the antimeridian for projections with a non-zero central
longitude. Every projection in `render/projection.py` is built with its default
`central_longitude=0`, so the two always agree today. A contract test (see
contracts/raster-engine.md) checks the cell-set equality for every registered projection,
so adding a shifted projection later fails loudly instead of silently disagreeing.

**Alternatives considered**:
- *Read uxarray's private `_gdf_cached_parameters["antimeridian_face_indices"]`*: this
  needs the polygon build to have run, and it is a private API.
- *Show every cell, including the edge cells*: the user rejected this in Clarification Q2.

## 3. Aggregation and point size (FR-003, Clarification Q1)

**Decision**: Aggregate with `datashader.Canvas.points(frame, "x", "y",
agg=ds.mean(var))`, then apply `tf.shade(..., how="linear")` exactly as the polygon path
does. Apply no `tf.spread` / `dynspread`.

**Rationale**:
- `Canvas.points` puts each point into exactly one pixel, which meets "exactly one screen
  pixel at every zoom level".
- `ds.mean` averages several cells that land in one pixel (Edge Cases) and skips NaN
  values. Cells with missing values are therefore left out, as they are in polygon mode.
- The value range for the color legend comes from the aggregate, as it does today (FR-007).

## 4. Performance (SC-001, SC-002, SC-003)

Prototype timings at 1,036,800 cells, 1000×600 pixels:

| Projection | Polygons: build + aggregate | Points: prepare + aggregate | Polygon re-aggregation (zoom) | Point re-aggregation (zoom) |
|---|---|---|---|---|
| PlateCarree (first run, includes JIT) | 3.17 s + 1.81 s | 1.01 s + 0.16 s | 0.49 s | 0.005 s |
| Robinson | 1.95 s + 0.54 s | 0.12 s + 0.00 s | 0.53 s | 0.004 s |
| Orthographic | 1.81 s + 0.27 s | 0.11 s + 0.00 s | 0.26 s | 0.004 s |

**Decision**: Cache the projected centers and the keep mask once per (dataset, projection).
After that, a variable or time-step change in point mode only slices the values
(`values[keep]`) and re-aggregates.

**Rationale**:
- SC-001 (switching to points within 2 s): measured 0.1–1.2 s. The first run pays a one-time
  datashader/numba compile cost, the same cost the polygon path already pays.
- SC-002 (at least 2× faster): measured 4–20× faster on first draw. With the cache,
  variable and time-step changes do nothing but aggregate.
- SC-003 (zoom at least as responsive): measured about 100× faster per re-aggregation.

The constitution requires before-and-after benchmark numbers in the PR. The new benchmark
test (see quickstart.md) produces them.

## 5. Threading

**Decision**: Projecting the centers and nodes happens on the main thread, the same as
`build_geodataframe()`. Aggregation (`Canvas.points` + shade) runs on the existing
`RasterEngine` background thread for pan and zoom.

**Rationale**: The 001 docstring in `render/raster.py` records that calling cartopy/PROJ off
the main thread intermittently crashes the app. `transform_points` is the same native code,
so the same rule applies. `Canvas.points` is pure numba/numpy, like `Canvas.polygons`.

## 6. Full extent in point mode

**Decision**: In point mode, the full extent ("zoom to everything", and the starting view
after opening a dataset or changing projection) is the bounding box of the kept, projected
cell centers. In polygon mode it stays the polygon bounding box, which is unchanged.

**Rationale**: Using the polygon bounds in point mode would force the slow polygon build and
cancel out the speed gain. The center bounding box is smaller by half a cell on each side,
which no one will notice. Switching modes keeps the current extent (FR-006), so the two full
extents never need to match.

## 7. Found along the way: uxarray stores every polygon twice when a projection is set (not fixed here)

When a projection is set, `uxarray/grid/geometry.py` computes
`np.where(~np.isnan(shells).any(axis=1))[0]` on an (n, nodes, 2) array. Every row index then
appears twice, once for x and once for y. As a result, the polygon geodataframe holds each
cell twice: 5,112 rows for 2,556 cells, and 2,592 rows for 1,296 cells in Orthographic.

Both copies carry the same value, so `ds.mean` is unaffected and polygon images are correct.
Polygon mode does twice the aggregation work it needs to, though.

Fixing this would change polygon mode's internals, so it is out of scope: FR-002 and SC-004
require polygon mode to stay exactly as it is. It is worth reporting upstream to uxarray. The
point path does not use this code.
