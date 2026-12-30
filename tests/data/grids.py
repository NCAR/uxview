"""Synthetic global lon/lat grids shared by tests, golden-image and benchmark scripts."""

from __future__ import annotations

import numpy as np
import uxarray as ux
import xarray as xr

from uxview.data.dataset import Dataset
from uxview.data.models import TimeStep, Variable


def make_global_face_vertices(step_deg: float) -> np.ndarray:
    """(n_face, 4, 2) lon/lat quads tiling -180..180 x -90..90 at `step_deg` spacing."""
    lon = np.linspace(-180.0, 180.0, round(360.0 / step_deg) + 1)
    lat = np.linspace(-90.0, 90.0, round(180.0 / step_deg) + 1)
    i, j = np.meshgrid(np.arange(lon.size - 1), np.arange(lat.size - 1), indexing="ij")
    i, j = i.ravel(), j.ravel()
    corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
    return np.stack([np.stack([lon[ci], lat[cj]], axis=-1) for ci, cj in corners], axis=1)


def make_global_dataset(step_deg: float) -> Dataset:
    """A global grid with two face variables: `v` (the cell index) and `w` (reversed)."""
    grid = ux.Grid.from_face_vertices(make_global_face_vertices(step_deg), latlon=True)
    index = np.arange(grid.n_face, dtype="float32")
    xrds = xr.Dataset(
        {"v": (("n_face",), index), "w": (("n_face",), index[::-1].copy())}
    )
    return Dataset(
        source_paths=[],
        label=f"synthetic-global-{step_deg}deg",
        uxds=ux.UxDataset(xrds, uxgrid=grid),
        variables=[
            Variable(name="v", display_name="v", has_time_dimension=False),
            Variable(name="w", display_name="w", has_time_dimension=False),
        ],
        time_steps=[TimeStep(index=0, label="(single time step)")],
        time_dim=None,
    )
