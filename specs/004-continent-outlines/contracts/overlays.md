# Contract: Overlays Menu and Outline Rendering

**Feature**: [../spec.md](../spec.md) | **Data model**: [../data-model.md](../data-model.md)

## 1. User interface (MainWindow)

| Element | Contract |
|---|---|
| Menu bar | Menus in order: `&File`, `&Overlays` (FR-001). |
| `&Overlays` menu | Holds exactly one action, `&Continental Boundaries` (FR-002). |
| `&Continental Boundaries` | `isCheckable() is True`. `isChecked() is True` right after `MainWindow()` is built, whatever the arguments (FR-003). Reachable with Alt+O, then C or the arrow keys (FR-011). |
| Toggling with a dataset open | Redraws at the current extent and viewport size within 0.5 s (SC-004), with no data reload or re-projection (FR-007). Lines appear when checked and disappear when unchecked. |
| Toggling with no dataset | No error and no redraw; the next plot uses the new state (edge case). |
| Opening a dataset, or changing projection, variable, time step, colormap or render mode | The plot shows outlines exactly when the action is checked (FR-004, FR-006, US3 scenario 3). |

## 2. `uxview.render.outlines`

```python
class OutlineLevel(StrEnum):
    COARSE = "coarse"
    DETAILED = "detailed"

DETAIL_ZOOM: float  # 2.0

def load_outlines(level: OutlineLevel) -> geopandas.GeoSeries
    """Bundled lon/lat lines for one level. Cached; no network access (FR-009)."""

@dataclass(frozen=True)
class ProjectedOutlines:
    projection: str
    coarse: geopandas.GeoDataFrame
    detailed: geopandas.GeoDataFrame
    full_width: float
    def for_view(self, x_range: tuple[float, float]) -> geopandas.GeoDataFrame: ...

def project_lines(lines: numpy.ndarray, projection: str) -> numpy.ndarray
    """MAIN-THREAD ONLY. Project lon/lat LineStrings; split at off-map points."""

def project_outlines(projection: str) -> ProjectedOutlines
    """MAIN-THREAD ONLY (cartopy/PROJ). Both levels through project_lines."""

def draw_outlines(outlines: ProjectedOutlines, x_range, y_range, width: int, height: int) -> PIL.Image.Image
    """Transparent RGBA layer with the view's lines in 1-px opaque black, pixel-aligned
    with datashader's canvas for the same ranges. Thread-safe."""
```

**Guarantees**:
- `load_outlines`:
  - reads only package resources;
  - never calls `cartopy.io.shapereader.natural_earth` and never opens a network
    connection.
- `project_lines` clamps longitudes to [-180, 180] first: Natural Earth has points a hair past 180°, which PROJ would wrap to the other edge of the map (found by the FR-008 test).
- `project_outlines` uses the same transform as the data
  (`get_projection(name).transform_points(PlateCarree(), lon, lat)`).
- Its output meets the `ProjectedOutlines` invariants in the data model: finite
  coordinates, lines of at least 2 points, and no segment longer than `full_width / 2`.
- `for_view` is pure and safe to call from any thread.

## 3. `uxview.render.raster.aggregate_and_shade`

New keyword-only-in-practice argument, last and defaulted:

```python
def aggregate_and_shade(frame, render_mode, variable_name, colormap, x_range, y_range,
                        plot_width, plot_height, value_range=None,
                        outlines: ProjectedOutlines | None = None) -> RasterResult
```

- `outlines=None`: the output is pixel-identical to today's (SC-006). Existing callers and
  golden images are unaffected.
- `outlines` given:
  - every pixel the selected level's lines pass through is opaque black `(0, 0, 0, 255)`,
    over data and empty areas alike;
  - all other pixels are unchanged;
  - `value_range` and `extend` are unaffected by the lines.
- Still pure numpy/numba/PIL and safe on the background thread.

## 4. `uxview.render.models.ZoomRasterRequest`

New last field, `outlines: ProjectedOutlines | None = None`. `_RasterJob.run` passes it
through to `aggregate_and_shade`.
