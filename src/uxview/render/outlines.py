"""Continent outlines (coastlines and land borders between countries) drawn over
the data (feature 004; contracts/overlays.md section 2).

The lines ship with the package as GeoParquet files, so drawing them never needs
an internet connection (FR-009). They come in two detail levels: coarse for wide
views, detailed once the user zooms in (FR-010a).
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from enum import StrEnum
from importlib import resources

import cartopy.crs as ccrs
import geopandas as gpd
import numpy as np
import shapely
from PIL import Image, ImageDraw

from uxview.render.projection import get_projection

DETAIL_ZOOM = 2.0
"""Detailed lines are drawn once the view is this many times narrower than the
whole map (research.md section 5)."""


class OutlineLevel(StrEnum):
    """Detail level of the bundled lines; the value is the resource file stem."""

    COARSE = "coarse"
    DETAILED = "detailed"


@functools.cache
def load_outlines(level: OutlineLevel) -> gpd.GeoSeries:
    """The bundled lon/lat LineStrings for one level, read once per process."""
    resource = resources.files("uxview") / "resources" / "outlines" / f"{level.value}.parquet"
    with resources.as_file(resource) as path:
        return gpd.read_parquet(path).geometry


def project_lines(lines: np.ndarray, projection: str) -> np.ndarray:
    """Project lon/lat LineStrings into a registered projection.

    MAIN-THREAD ONLY: calls cartopy/PROJ (see render/raster.py). Uses the same
    `transform_points` call UXarray uses for the data, so outlines and data line
    up exactly. Points that fall off the map (e.g. the far side of the globe in
    Orthographic) come back non-finite; lines are split there, and pieces of
    fewer than 2 points are dropped.
    """
    coords, line_index = shapely.get_coordinates(lines, return_index=True)
    # Natural Earth has points a hair past +/-180 (e.g. 180.00000044); PROJ wraps
    # those to the other edge of the map, drawing a line straight across it.
    lon = np.clip(coords[:, 0], -180.0, 180.0)
    projected = get_projection(projection).transform_points(
        ccrs.PlateCarree(), lon, coords[:, 1]
    )[:, :2]
    visible = np.isfinite(projected).all(axis=1)
    # A new piece starts at every new source line and at every switch between
    # visible and hidden points.
    starts = np.ones(len(projected), dtype=bool)
    starts[1:] = (line_index[1:] != line_index[:-1]) | (visible[1:] != visible[:-1])
    piece = np.cumsum(starts)[visible]
    projected = projected[visible]
    _, piece, counts = np.unique(piece, return_inverse=True, return_counts=True)
    long_enough = counts[piece] >= 2
    _, piece = np.unique(piece[long_enough], return_inverse=True)
    if len(piece) == 0:
        return np.array([], dtype=object)
    return shapely.linestrings(projected[long_enough], indices=piece)


@dataclass(frozen=True)
class ProjectedOutlines:
    """Both detail levels in one projection, ready to draw.

    Built on the main thread by `project_outlines()`, then read-only, so it is
    safe to hand to the background `RasterEngine`.
    """

    projection: str
    coarse: gpd.GeoDataFrame
    detailed: gpd.GeoDataFrame
    full_width: float
    """Projected x-span of the coarse lines: the reference for the detail switch."""

    def for_view(self, x_range: tuple[float, float]) -> gpd.GeoDataFrame:
        """The lines to draw for a view this wide (FR-010a)."""
        view_width = x_range[1] - x_range[0]
        if view_width * DETAIL_ZOOM <= self.full_width:
            return self.detailed
        return self.coarse


def draw_outlines(
    outlines: ProjectedOutlines,
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    width: int,
    height: int,
) -> Image.Image:
    """A transparent `width` x `height` RGBA layer with the outlines for this view
    drawn as 1-pixel opaque black lines, pixel-aligned with datashader's canvas
    for the same ranges (row 0 at the top).

    Drawn with PIL rather than datashader's `Canvas.line`: no numba compile on
    the first plot of a run (about 1.8 s with datashader) and faster per redraw
    (research.md section 4). Pure numpy/shapely/PIL; safe on the background thread.
    """
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    geometries = np.asarray(outlines.for_view(x_range).geometry.values)
    min_x, min_y, max_x, max_y = shapely.bounds(geometries).T
    in_view = (
        (max_x >= x_range[0]) & (min_x <= x_range[1])
        & (max_y >= y_range[0]) & (min_y <= y_range[1])
    )
    coords, line_index = shapely.get_coordinates(geometries[in_view], return_index=True)
    if len(coords) == 0:
        return layer
    # PIL truncates to whole pixels. Datashader's bins include their lower edge,
    # so a y exactly on a row boundary belongs to the row above it (counting
    # from the top); one float step down makes PIL agree.
    rows_from_top = height - (coords[:, 1] - y_range[0]) / (y_range[1] - y_range[0]) * height
    pixels = np.column_stack([
        (coords[:, 0] - x_range[0]) / (x_range[1] - x_range[0]) * width,
        np.nextafter(rows_from_top, -np.inf),
    ])
    draw = ImageDraw.Draw(layer)
    for line in np.split(pixels, np.flatnonzero(np.diff(line_index)) + 1):
        draw.line(line.ravel().tolist(), fill=(0, 0, 0, 255), width=1)
    return layer


def project_outlines(projection: str) -> ProjectedOutlines:
    """Project both detail levels into `projection`. MAIN-THREAD ONLY (cartopy/PROJ)."""
    coarse, detailed = (
        gpd.GeoDataFrame(geometry=project_lines(load_outlines(level).values, projection))
        for level in (OutlineLevel.COARSE, OutlineLevel.DETAILED)
    )
    min_x, _, max_x, _ = coarse.total_bounds
    return ProjectedOutlines(
        projection=projection,
        coarse=coarse,
        detailed=detailed,
        full_width=float(max_x - min_x),
    )
