# Research: Continent Outlines Overlay

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Date**: 2026-12-31

All numbers below were measured on the project owner's arm64 Mac with the project's environment:
- geopandas 1.1.4, shapely 2.1.2, pyarrow 25.0.0;
- datashader 0.19.1, cartopy 0.25.0, uxarray 2026.12.0.

The data was Natural Earth files from cartopy's local cache. Scratch scripts were used; none of
them are committed.

## 1. Outline data source and detail levels

**Decision**: Natural Earth, at two scales:
- **coarse**: 1:110M;
- **detailed**: 1:10M, simplified to 0.005° (about 550 m).

Each level combines two Natural Earth layers:
- `coastline`;
- `admin_0_boundary_lines_land` (land borders between countries).

**Rationale**:
- Natural Earth is public domain and is the standard source for this kind of map.
- It is what cartopy already uses, so it matches what users expect from map plots.
- The user chose to prepare the data with GeoPandas, and GeoPandas reads these files directly.

| Level | Lines | Points | Notes |
|---|---|---|---|
| coarse (1:110M) | 465 | 8,236 | Within about 1 screen pixel at the whole-globe view (SC-002). |
| detailed (1:10M) | 4,648 | 488,252 → 261,228 after `simplify(0.005)` | Error from simplifying is ≤ 0.005° (about 0.55 km), far inside the 10 km target. |

**Alternatives considered**:
- *1:50M as a middle level*: it isn't in the local cache. A third level adds complexity, and
  §5 shows two levels are enough.
- *Only 1:10M*: draws dense, noisy lines at the global view, and is the option the user
  turned down in clarify (Q3).
- *`simplify_coverage`*: it is for polygons that share edges. These layers are separate
  lines, so plain `simplify` is right.
- *The `geopandas.datasets` sample maps*: removed in GeoPandas 1.0.

## 2. Shipping the data so it works offline (FR-009, SC-005)

**Decision**:
- Ship two GeoParquet files (zstd-compressed, geometry only, EPSG:4326) inside the package:
  - `src/uxview/resources/outlines/coarse.parquet`, about 0.12 MB;
  - `src/uxview/resources/outlines/detailed.parquet`, about 2.7 MB.
- Read them with `geopandas.read_parquet` through `importlib.resources`.
- A developer-only script, `scripts/build_outlines.py`, regenerates them. It uses
  `cartopy.io.shapereader.natural_earth()` to fetch the source, then GeoPandas to merge,
  explode, simplify and write.
- Declare `pyarrow>=14` as a direct dependency. It is already installed, because
  spatialpandas requires it, but `read_parquet` needs it directly. This is the same lesson
  as #8, where geopandas was a missing direct dependency.

**Rationale**:
- Today cartopy downloads Natural Earth the first time it is used, which fails offline.
  Bundling removes that network dependency entirely.
- Parquet was the smallest of the formats tried for the detailed level:

  | Format | Size of the detailed level |
  |---|---|
  | Parquet | 4.8 MB unsimplified, 2.7 MB simplified |
  | GeoPackage | 9.0 MB |
  | FlatGeobuf | 8.1 MB |

- Reading either file takes ≤ 0.08 s. Loading is cached once per process.

**Alternatives considered**:
- *Pointing cartopy at its offline data directory*: still needs the files shipped, and adds
  configuration.
- *A raw numpy `.npz` of coordinates*: smaller, but it bypasses GeoPandas, which the user
  asked for.
- *Shapefiles*: four or five files per layer, and larger.

**Licensing**: Natural Earth is public domain. `resources/outlines/README.md` records:
- the source;
- the Natural Earth version fetched;
- the simplification tolerance;
- the command to regenerate the files.

## 3. Projecting the outlines

**Decision**:
- Project with `projection.transform_points(PlateCarree(), lon, lat)` on the coordinate
  array from `shapely.get_coordinates`. This is the call UXarray's `to_geodataframe()` uses
  for the data.
- Points that land off the globe come back as non-finite. Split lines at those points and
  drop any piece with fewer than 2 points.
- Rebuild the LineStrings with `shapely.linestrings(coords, indices=...)`.
- This runs on the main thread, once per projection, for both levels.

**Rationale**:

| Method | Detailed level, per projection | Notes |
|---|---|---|
| cartopy `project_geometry` (per geometry) | 3.3 s (Robinson), 5.8 s (Orthographic) | Too slow for a projection change. |
| Vectorized transform plus split (chosen) | 60–90 ms | |
| Coarse level, either method | ≤ 0.13 s | |

- Using the same transform as the data gives exact alignment between outlines and data
  (SC-002).
- **Orthographic**: 188,072 of the 488,252 points fall on the far side and are dropped. Only
  the visible side is drawn (US2 scenario 4, FR-008).
- **180° meridian**: Natural Earth already splits lines at ±180°, and every registered
  projection is centered on 0° longitude. The longest projected segment after splitting is
  52 km, out of a map width of 13,000–40,000 km, so nothing streaks across the map (FR-008).
- PROJ must stay on the main thread; that rule is unchanged (see `render/raster.py`).

**Known limitation**: in Orthographic, a line that crosses the edge of the globe stops at its
last visible point instead of exactly on the edge. The gap is less than one segment, about
2 km at the detailed level, and isn't visible at the whole-globe view.

**Alternatives considered**: `GeoDataFrame.to_crs(proj.proj4_init)` is just as fast. But it
goes through a proj4 string instead of the cartopy object the data uses, so the two could
drift apart in theory.

## 4. Drawing the outlines

**Revised during implementation (T021)**: the first design, below as "Original decision",
added about 1.8 s to the **first** plot of every run. That broke feature 003's SC-001: the
first plot starting in Points went from 0.33 s to 2.37 s, against 3.85 s in Polygons. The
slow suite caught it. The cost was a one-time compile of numba code:
- `Canvas.line`: 0.84 s;
- `tf.shade` on a boolean aggregate plus `tf.stack`: 0.96 s.

**Decision**:
- `render.outlines.draw_outlines()` draws the lines with PIL `ImageDraw.line` (1 px, opaque
  black) on a transparent RGBA layer the size of the canvas.
- It uses only lines whose bounds touch the view.
- It maps coordinates to pixels the same way datashader bins them. A y exactly on a row
  boundary goes to the row above, through `np.nextafter`, because PIL truncates.
- `aggregate_and_shade()` puts the layer over the data with `Image.alpha_composite`.
- With outlines off (`outlines=None`), none of this code runs.
- There is no compile step. Measured per redraw, 1000×600:
  - coarse whole view: 1.1 ms;
  - detailed at 2× zoom: 11 ms;
  - detailed at 8× zoom: 1.6 ms.

  The datashader version took 10–21 ms.

**Original decision (replaced)**: draw with `canvas.line(outlines, geometry="geometry",
agg=ds.any())` on the data's `datashader.Canvas`, shade it black, and `tf.stack` it over
the data.

**Rationale**:
- Drawing happens inside the background `RasterEngine` job, so pan and zoom stay off the GUI
  thread with no new threading code.
- The lines go into the same image as the data. They can never be misplaced or lag behind
  it, and drawing them last puts them on top (FR-004).
- Lines are drawn wherever they fall in the view, including empty areas (edge case).
- With outlines off, the output is byte-for-byte today's pipeline (SC-006, FR-005).
- Pixel alignment with the data is pinned by `tests/unit/test_raster.py`: the outline row
  matches the data row at an exact bin boundary.

**Alternatives considered**:
- *A Qt `QGraphicsPathItem` over the pixmap*: needs its own mapping from data to scene
  coordinates, which must be kept in step with the raster on every pan and zoom. It also
  draws on the GUI thread.
- *Antialiased lines (`line_width>0`)*: slower, and the spec asks for thin lines only.
  Could be revisited later.

## 5. Choosing the detail level by zoom (FR-010a)

**Decision**:
- `ProjectedOutlines` records `full_width`, the projected x-span of the coarse lines.
- The detailed lines are used when `full_width / view_width ≥ DETAIL_ZOOM`, with
  `DETAIL_ZOOM = 2.0`. Otherwise the coarse lines are used.
- The choice is made per redraw inside `aggregate_and_shade()`, from the request's
  `x_range`, so it works on the background thread with no projection calls.

**Rationale**:

| View | Width of 1 px (about 1000 px across) | Level used |
|---|---|---|
| Whole globe | about 0.36° (40 km) | coarse, within about 1 px |
| 2× zoom | about 0.18° (20 km) | detailed, error < 1 km |

The threshold is a single constant. The manual pass (quickstart) checks that the switch
isn't visually jarring. It may be tuned during implementation; the chosen value goes in the
PR.

Cost of drawing the lines (warm, 1000×600, Robinson):

| Level | Whole view | Zoomed 8× |
|---|---|---|
| coarse | 10.6 ms | 9.4 ms |
| detailed | 21.3 ms | 9.7 ms |

About 9 ms of each figure is fixed overhead (canvas set-up and shading). Pre-converting the
lines to spatialpandas saved at most 5 ms, and the conversion itself costs 75 ms. It isn't
worth it.

## 6. Performance budget (SC-003, SC-004)

Measured redraw ("re-aggregate") at 1M cells, from `specs/002-point-render-mode/benchmarks.md`:

| Mode | Redraw today | With outlines (estimate) | Increase |
|---|---|---|---|
| Polygons | 0.46 s | +10–21 ms | about 2–5%, meets the ≤ 20% target |
| Points | 0.014 s | +10–21 ms | **about 70–150%, misses the ≤ 20% target** |

**Finding**: SC-003's original wording ("≤ 20% longer") can't be met in Points mode. Points
mode is so fast that the outlines' fixed cost of about 10 ms dominates. The whole redraw would
still take only about 25–35 ms.

**Decision**: the project owner amended SC-003 on 2026-12-31 to "≤ 20% longer **or** ≤ 25 ms
longer, whichever is larger". Points mode, at +10–21 ms, fits the 25 ms allowance.

**Measured after implementation** (PIL drawing, §4; benchmarks.md):

| Mode | Increase |
|---|---|
| Polygons | +1–6 ms (≤ 2%) |
| Points | +1–2 ms (about 10–18%) |

Both modes are within the original 20% limit as well as the amended one.

**SC-004 (toggle ≤ 0.5 s)**: toggling re-aggregates the existing frame at the current extent
through `RasterEngine`, so the data is not reloaded or re-projected.
- Polygons: about 0.46 s plus the lines. That is near the limit, so the slow benchmark
  measures it.
- Fallback if it goes over: keep the last shaded data image and only add or remove the line
  layer (≤ 25 ms).

**Projection change**: adds about 0.1 s to project both levels, on top of the existing polygon
rebuild of several seconds at 1M cells. Projection is skipped while outlines are off.

**Memory**: the projected copies of both levels hold about 270k points × 16 bytes ≈ 4.5 MB
per projection. Only the current projection is cached.

## 7. Menu and toggle behavior (FR-001 to FR-003, FR-007, FR-011)

**Decision**:
- `menuBar().addMenu("&Overlays")` comes right after `&File`.
- It holds one `QAction("&Continental Boundaries", checkable=True, checked=True)`, created
  in `MainWindow.__init__`. So it is checked at every start, and nothing is saved between
  launches.
- `toggled(bool)` does the following:
  - stores nothing beyond the action's own state;
  - with a dataset open, submits a `ZoomRasterRequest` for the current extent and viewport
    size, with `outlines` set to the projected outlines or to `None`;
  - with no dataset open, does nothing (edge case).
- Keyboard access (FR-011) comes free from Qt's `&` access keys and standard menu
  navigation, the same as the File menu.

**Rationale**:
- The action's checked state is the single source of truth. Projection, dataset,
  variable, time-step and render-mode changes all read it, so a hidden overlay stays
  hidden (US3 scenario 3).
- Re-submitting through the engine keeps zoom and pan and reuses the cached frame (FR-007).
