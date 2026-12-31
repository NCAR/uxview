# Data Model: Continent Outlines Overlay

**Feature**: [spec.md](./spec.md) | **Research**: [research.md](./research.md)

## OutlineLevel (new, `render/outlines.py`)

`StrEnum` with values `COARSE = "coarse"` and `DETAILED = "detailed"`.

| Value | Source | Bundled file |
|---|---|---|
| `COARSE` | Natural Earth 1:110M coastline + land borders | `resources/outlines/coarse.parquet` |
| `DETAILED` | Natural Earth 1:10M coastline + land borders, `simplify(0.005°)` | `resources/outlines/detailed.parquet` |

The value is also the file stem.

## Outline lines (bundled data, read-only)

A GeoParquet file per level:
- geometry column only;
- every row is a `LineString` (multi-part lines are split into separate rows when the file
  is built);
- CRS EPSG:4326, so x is longitude in [-180, 180] and y is latitude in [-90, 90].

`load_outlines(level)` reads a level once per process (cached) and returns a GeoSeries of
lon/lat lines.

**Validation**:
- non-empty;
- all coordinates finite and inside the lon/lat bounds;
- the coarse level has fewer points than the detailed level.

## ProjectedOutlines (new, frozen dataclass, `render/outlines.py`)

Both levels in one map projection, ready to draw. It is built only on the main thread
(PROJ); after that it is read-only and safe to pass to the background `RasterEngine`.

| Field | Type | Meaning |
|---|---|---|
| `projection` | `str` | Registered projection name it was built for (cache key) |
| `coarse` | `geopandas.GeoDataFrame` | Projected coarse lines (`geometry` column, LineStrings) |
| `detailed` | `geopandas.GeoDataFrame` | Projected detailed lines |
| `full_width` | `float` | Projected x-span of the coarse lines; the reference for the detail switch |

**Invariants**:
- Every coordinate is finite. Off-globe points are removed by splitting the lines at them.
- Every line has at least 2 points.
- No segment crosses the map: none is longer than half of `full_width` (FR-008).

**Operations**:
- `project_outlines(projection: str) -> ProjectedOutlines`: MAIN-THREAD ONLY.
- `ProjectedOutlines.for_view(x_range) -> GeoDataFrame`: returns `detailed` when
  `full_width / (x_range[1] - x_range[0]) >= DETAIL_ZOOM` (2.0), otherwise `coarse`
  (FR-010a). Pure and thread-safe.

## Overlay state (MainWindow)

| State | Where | Initial | Changes when |
|---|---|---|---|
| Continental Boundaries on/off | `MainWindow._outlines_action.isChecked()` | `True` at every start (FR-003) | The user toggles the menu item. Nothing else changes it (US3 scenario 3). |
| Cached projected outlines | `MainWindow._projected_outlines: ProjectedOutlines \| None` | `None` | Built lazily when outlines are on and a plot is drawn. Rebuilt when `projection` no longer matches the current projection. Never built while outlines are off. |

## Changes to existing models

| Model | Change |
|---|---|
| `ZoomRasterRequest` (`render/models.py`) | New field `outlines: ProjectedOutlines \| None = None`. `None` means no outlines (today's output). |
| `aggregate_and_shade()` (`render/raster.py`) | New keyword `outlines: ProjectedOutlines \| None = None`. When given, it draws `outlines.for_view(x_range)` in black on the same canvas, over the data. |
| `RasterRequest` / `rasterize()` | Unchanged; they stay outline-free. |
