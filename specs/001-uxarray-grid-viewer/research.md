# Research: UXarray Unstructured Grid Viewer

## 1. GUI toolkit: PySide6 vs. PyQt6

**Decision**: PySide6.

**Rationale**: The user named both as acceptable. PySide6 is the Qt Company's official
Python binding, licensed LGPL, which avoids the GPL/commercial-license friction that
PyQt6 (GPL or paid commercial license) would impose on distributing this application.
APIs are near-identical between the two, so the choice has no material effect on the
design in this plan.

**Alternatives considered**: PyQt6 — rejected only on licensing grounds, not
capability; the two are functionally interchangeable for everything this feature needs.

## 2. Rendering pipeline: how UXarray + datashader actually compose

**Decision**: Do not route through HoloViews' interactive plotting layer
(`UxDataArray.plot.polygons()` / `hvplot.polygons`). Instead:

1. `uxda.to_geodataframe()` — a documented, public UXarray method — converts the
   selected `UxDataArray` (one variable, one time step) into a `spatialpandas.GeoDataFrame`
   with a `geometry` column of face polygons and a data column of face-centered values.
2. Feed that GeoDataFrame directly into `datashader.Canvas(plot_width=..., plot_height=...,
   x_range=..., y_range=...).polygons(gdf, geometry='geometry', agg=ds.mean('<var>'))`
   to get an aggregated 2D `xarray.DataArray` sized to the current view's pixel dimensions.
3. `datashader.transfer_functions.shade(agg, cmap=...)` produces a datashader `Image`;
   `.to_pil()` converts it to a `PIL.Image`, whose raw RGBA buffer is wrapped in a
   `QImage` (`QImage(bytes, width, height, bytesPerLine, QImage.Format_RGBA8888)`) with
   no HoloViews/Bokeh involvement at any point.

**Rationale**: `UxDataArray.plot.polygons()` explicitly returns "a holoviews object
requiring browser rendering (via bokeh or matplotlib backend)" — verified against
UXarray's own API docs. That is fundamentally the wrong shape of output for a native
Qt widget: HoloViews/Bokeh's interactive redraw model assumes a live Python kernel
serving a browser tab (or a static matplotlib figure), neither of which is "a QImage
this frame." `to_geodataframe()` + raw `datashader.Canvas.polygons()` + `shade()` is
the documented, public path to get pixel data UXarray/datashader can produce without
a browser in the loop, while still getting datashader's core benefit: aggregation
happens directly to the current viewport's pixel grid, so a million-face mesh never
needs to be rendered as a million on-screen vector shapes.

**Alternatives considered**:
- `hvplot.polygons(..., rasterize=True)` rendered via HoloViews' matplotlib backend to
  a static image, then re-rendered on every pan/zoom — rejected: adds a heavyweight,
  browser/notebook-oriented dependency chain for output this plan can get more directly,
  and matplotlib-backend HoloViews rasterization is not designed for a tight
  interactive re-render loop.
- Using `Grid.to_polycollection()` (matplotlib `PolyCollection`) and letting matplotlib
  render everything — rejected for large grids: matplotlib must handle every face as a
  vector primitive, which does not scale to multi-million-face meshes the way
  datashader's rasterization does; this is precisely the performance problem datashader
  solves.

## 3. Opening a dataset: single-file vs. grid-file + data-file(s)

**Decision**: UXarray's loader always conceptually wants a grid source and one or more
data sources; this plan auto-detects which the user gave:
- If the researcher selects exactly one file, treat it as both the grid and the data
  source: `uxarray.open_dataset(grid_filename=path, filename_or_obj=path)`.
- If the researcher selects a grid file plus one or more separate data files, pass them
  through directly: `uxarray.open_dataset(grid_filename=grid_path, filename_or_obj=data_paths)`.

**Rationale**: This directly implements FR-001 (resolved in `/speckit-clarify`: support
both, auto-detected) using UXarray's actual API shape rather than inventing a new one.

**Alternatives considered**: Forcing the user to always specify grid and data
separately — rejected because it fails the common case (many UGRID-convention files
already embed both mesh topology and data in one NetCDF file) and would violate the
User Experience Consistency principle by adding unnecessary steps to the common path.

## 4. Pan/zoom interaction model

**Decision**: `QGraphicsView` displaying a single `QGraphicsPixmapItem` built from the
current `QImage`. Mouse wheel/trackpad scroll adjusts a zoom factor centered on the
cursor position (per FR-006, resolved in `/speckit-clarify`); click-and-drag pans.
Each interaction updates the current data-space `x_range`/`y_range`, which triggers a
new datashader aggregation at the view's current pixel size — the displayed image is
always freshly aggregated at the current extent and resolution, not a stretched/scaled
copy of a previous render.

**Rationale**: Re-aggregating on every interaction (rather than just zooming a bitmap)
is the entire point of using datashader here — it keeps the rendered detail correct at
any zoom level instead of pixelating a fixed-resolution raster. To keep the UI
responsive (constitution Performance Requirements), aggregation runs on a background
`QThreadPool` worker and the displayed image updates when the result is ready, with
rapid successive interactions debounced so only the latest requested extent is computed.

**Alternatives considered**: Zooming/panning a static bitmap (no re-aggregation) —
rejected: fast but loses spatial detail when zoomed in, defeating the reason
datashader was chosen over a single fixed-resolution matplotlib render.

## 5. Testing strategy for the GUI layer

**Decision**: `pytest-qt` drives `QApplication`/widget-level integration tests
(simulating variable/time-step widget changes and wheel events); the rasterization
pipeline (`data/dataset.py`, `render/raster.py`, `render/qimage.py`) is tested as plain
Python with small synthetic unstructured-grid fixtures, independent of Qt.

**Rationale**: Matches the constitution's Testing Standards principle (automated tests
for golden path + edge cases) while keeping the rasterization logic testable without
spinning up a display server, per Code Quality's single-purpose-module guidance.

**Alternatives considered**: End-to-end-only testing via manual QA — rejected; the
constitution treats this as NON-NEGOTIABLE and manual-only verification does not scale
as a regression guard.

## 6. Packaging/distribution scope

**Decision**: Out of scope for this feature. The app runs from source via
`python -m uxview` (or an equivalent console-script entry point); no installer,
bundling (e.g., PyInstaller), or app-store packaging is part of this plan.

**Rationale**: Not requested in the spec or by the user; adding it now would be scope
creep beyond the three user stories being planned.
