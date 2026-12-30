from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import cartopy.crs as ccrs
import numpy as np
import pandas as pd

from uxview.render.projection import get_projection

if TYPE_CHECKING:
    from uxview.data.dataset import Dataset
    from uxview.data.models import TimeStep, Variable


@dataclass(frozen=True)
class CellCenters:
    """Projected cell-center positions of one dataset grid under one projection
    (data-model.md). `keep` marks exactly the cells polygon mode draws; `x`/`y`
    hold the projected centers of those kept cells only."""

    projection: str
    keep: np.ndarray
    x: np.ndarray
    y: np.ndarray


def build_cell_centers(dataset: Dataset, projection: str) -> CellCenters:
    """Project the grid's cell centers, keeping only the cells polygon mode draws.

    MAIN-THREAD ONLY: like `raster.build_geodataframe()`, this calls cartopy/PROJ
    (`transform_points`), which intermittently crashes off the main thread.

    The keep mask copies uxarray's own polygon exclusions (research.md section 2):
    cells crossing the antimeridian (`periodic_elements="exclude"`), and cells with
    a corner that projects to NaN (e.g. the far side of the globe in Orthographic).
    `antimeridian_face_indices` is computed relative to longitude 0, which matches
    every registered projection because they all use central_longitude=0; the
    contract test checks the cell sets agree for each one.
    """
    grid = dataset.uxds.uxgrid
    crs = get_projection(projection)
    source = ccrs.PlateCarree()

    keep = np.ones(grid.n_face, dtype=bool)
    keep[grid.antimeridian_face_indices] = False

    nodes = crs.transform_points(source, grid.node_lon.values, grid.node_lat.values)
    node_is_nan = np.isnan(nodes[:, 0]) | np.isnan(nodes[:, 1])
    connectivity = grid.face_node_connectivity.values
    valid_corner = connectivity >= 0
    corner_is_nan = node_is_nan[np.where(valid_corner, connectivity, 0)] & valid_corner
    keep &= ~corner_is_nan.any(axis=1)

    centers = crs.transform_points(
        source, grid.face_lon.values[keep], grid.face_lat.values[keep]
    )
    return CellCenters(
        projection=projection,
        keep=keep,
        x=centers[:, 0].astype(np.float64),
        y=centers[:, 1].astype(np.float64),
    )


def build_point_frame(
    dataset: Dataset, variable: Variable, time_step: TimeStep, centers: CellCenters
) -> pd.DataFrame:
    """One (variable, time step) slice as a point frame: columns `x`, `y` and the
    variable's values at the kept cells. No projection work, so it is cheap to
    rebuild on every variable or time-step change."""
    da = dataset.uxds[variable.name]
    if variable.has_time_dimension:
        da = da.isel({dataset.time_dim: time_step.index})
    return pd.DataFrame(
        {"x": centers.x, "y": centers.y, variable.name: np.asarray(da.values)[centers.keep]}
    )
