# UXarray Viewer

A native desktop GUI for exploring unstructured-grid scientific datasets. Open
a grid + data file (or a single combined file), pick a variable and time
step, choose a colormap and map projection, draw cells as polygons or points,
and pan/zoom around the result.

Built on [UXarray](https://github.com/UXARRAY/uxarray) for reading
unstructured grids and [datashader](https://datashader.org/) for
rasterization, in a native [PySide6](https://doc.qt.io/qtforpython/) window —
no browser or notebook required.

## Features

- **Open a dataset** as a single combined grid+data file, or a grid file plus
  one or more separate data files (auto-detected either way)
- **Variable and time-step selectors**, populated from whatever the opened
  dataset actually contains
- **Colormap selector** — a curated set of common matplotlib colormaps
  (`viridis`, `plasma`, `inferno`, `magma`, `cividis`, `turbo`, `jet`,
  `rainbow`, `coolwarm`, `RdBu`, `RdBu_r`, `seismic`, `Spectral`, `Greys`,
  `YlOrRd`, `terrain`)
- **Map projection selector** — `PlateCarree`, `Robinson`, `Mollweide`,
  `Miller`, `Mercator`, `Orthographic`, `EqualEarth` (via cartopy)
- **Render selector** — `Polygons` (each cell filled, the default) or `Points`
  (each cell drawn as one pixel at its center). Points draws several times
  faster on very large grids, and zoom/pan is near-instant; on coarse grids
  zoomed in, the points are visibly separate. The starting mode can be set
  with `--render` (see Usage)
- **Mouse zoom and pan**, re-rendered at full detail for the current view
  rather than stretching a fixed-resolution image
- **Annotated colorbar** with a fixed color range per variable, taken from
  the time step shown when the variable is first displayed, so zooming,
  panning and changing the time step never recolor the data. **Recalculate
  range** (below the colorbar) rescales to the time step on screen; values
  outside the range are drawn in the end colors and marked by arrows on the
  colorbar
- Scales to large unstructured grids (verified against a real 655k-face MPAS
  30 km global mesh)

## Installation

Requires Python 3.12+ (the uxarray versions this is tested with require it).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Usage

```bash
# Launch with no dataset loaded, then use File > Open...
uxview

# Open a single combined grid+data file
uxview combined.nc

# Open a grid file plus one or more separate data files
uxview grid.nc data.nc

# Start in Points instead of Polygons (any order, any letter case)
uxview --render points grid.nc data.nc
```

`--render points|polygons` sets how cells are drawn at startup (default:
`polygons`). Use `points` for very large grids, where it skips the slow polygon
drawing and shows the first plot several times sooner. Use `polygons` for
coarse grids, where points leave visible gaps. You can still switch in the
window's **Render** selector.

The **File** menu also offers **Open Combined Dataset...** (one file) and
**Open Grid + Data Files...** (an explicit grid-file picker followed by a
data-file picker, so which file is the grid is never ambiguous).

## Development

```bash
pytest tests/                 # full test suite (skips ~1M-cell benchmarks)
pytest -m slow tests/unit/test_raster_benchmark.py -s   # ~1M-cell benchmarks
pytest tests/unit tests/contract   # no display needed
pytest tests/integration      # pytest-qt widget tests

ruff check src tests          # lint
ruff format src tests         # format
mypy src                      # type-check
```

## Architecture

Rasterization deliberately bypasses UXarray's HoloViews-based plotting
(`plot.polygons()`), which returns a Bokeh/browser-bound object. Instead:

```
Polygons: UxDataArray.to_geodataframe(projection=...)
              -> datashader.Canvas.polygons()  (aggregates directly to the current viewport)
Points:   Grid.face_lon/face_lat projected once per dataset + projection (cached)
              -> datashader.Canvas.points()    (one pixel per cell center)
    -> datashader.transfer_functions.shade()
    -> QImage
```

Point mode shows exactly the cells polygon mode shows: it leaves out the same
antimeridian-crossing cells and the cells not visible in the projection.

Reprojection (cartopy/PROJ) only ever runs on the main thread — building
either frame touches native code that is not safe to call from a background
thread. Pan/zoom reuses the already-built frame and runs only the
(thread-safe) aggregation step in a background `QThreadPool`, so interaction
never blocks the GUI.

Full design history — spec, research decisions, data model, and task
breakdown — lives under
[`specs/001-uxarray-grid-viewer/`](specs/001-uxarray-grid-viewer/) and
[`specs/002-point-render-mode/`](specs/002-point-render-mode/), produced
via the [spec-kit](https://github.com/github/spec-kit) workflow. Project
governance/principles are in
[`.specify/memory/constitution.md`](.specify/memory/constitution.md).

## Scope

Out of scope for now: on-screen metadata display, additional colormaps/
projections beyond the curated lists above, and packaging/installer builds.
