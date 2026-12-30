from __future__ import annotations

import os

import numpy as np
import pytest
import uxarray as ux
import xarray as xr

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# A tiny 3-face synthetic grid, built entirely in-memory via UXarray's own grid
# constructor -- no dependency on any external sample-data repository.
_FACE_VERTICES = [
    [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)],
    [(10.0, 0.0), (20.0, 0.0), (20.0, 10.0), (10.0, 10.0)],
    [(0.0, 10.0), (10.0, 10.0), (10.0, 20.0), (0.0, 20.0)],
]
N_FACE = len(_FACE_VERTICES)
# Deliberately different from N_FACE: when a data file's time dimension has the
# same length as n_face, UXarray/xarray can ambiguously match dimensions by size
# instead of by name when opening a separate grid + data file pair, silently
# mislabeling the data as face-by-face instead of time-by-face.
N_TIME = 4


def _make_grid() -> ux.Grid:
    return ux.Grid.from_face_vertices(_FACE_VERTICES, latlon=True)


@pytest.fixture
def grid_path(tmp_path):
    """A standalone grid-topology file (no data variables)."""
    path = tmp_path / "grid.nc"
    _make_grid().to_xarray().to_netcdf(path)
    return path


@pytest.fixture
def multi_var_multi_time_data_path(tmp_path):
    """A data file with two face-centered variables across multiple time steps,
    plus one non-spatial scalar variable that must NOT be offered as plottable."""
    rng = np.random.default_rng(0)
    dataset = xr.Dataset(
        {
            "temperature": (("time", "n_face"), rng.random((N_TIME, N_FACE)).astype("float32")),
            "pressure": (("time", "n_face"), rng.random((N_TIME, N_FACE)).astype("float32")),
            "model_version": ((), np.float32(1.0)),
        },
        coords={"time": np.arange(N_TIME)},
    )
    path = tmp_path / "data.nc"
    dataset.to_netcdf(path)
    return path


@pytest.fixture
def single_var_single_time_combined_path(tmp_path):
    """A single combined file: grid topology + one time-invariant variable."""
    grid_ds = _make_grid().to_xarray()
    data_ds = xr.Dataset({"temperature": (("n_face",), np.array([1.0, 2.0, 3.0], dtype="float32"))})
    path = tmp_path / "combined.nc"
    xr.merge([grid_ds, data_ds]).to_netcdf(path)
    return path


@pytest.fixture
def mpas_style_data_path(tmp_path):
    """A data file using MPAS's naming convention: the record/time dimension is
    "Time" (capital T), with no associated coordinate array -- unlike the "time"
    (lowercase, with coordinate values) convention used elsewhere in this file.
    Reproduces the real-world case that silently excluded every variable before
    dimension detection was made name-agnostic.
    """
    rng = np.random.default_rng(0)
    dataset = xr.Dataset(
        {
            "t2m": (("Time", "n_face"), rng.random((N_TIME, N_FACE)).astype("float32")),
        }
    )
    path = tmp_path / "diag.nc"
    dataset.to_netcdf(path)
    return path


@pytest.fixture
def invalid_dataset_path(tmp_path):
    """A file that is not a valid netCDF/unstructured-grid dataset at all."""
    path = tmp_path / "not_a_dataset.nc"
    path.write_text("this is plain text, not netCDF")
    return path


@pytest.fixture(scope="session")
def global_grid_dataset():
    """A global 5-degree lon/lat grid (2,592 cells) with `v` = cell index and `w`
    reversed, shared with the golden-image and benchmark scripts in tests/data/."""
    from tests.data.grids import make_global_dataset

    return make_global_dataset(5.0)
