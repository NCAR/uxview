from __future__ import annotations

import time

import numpy as np
import pytest
import uxarray as ux
import xarray as xr

from uxview.data.dataset import Dataset
from uxview.data.models import Variable
from uxview.render.models import RasterRequest
from uxview.render.raster import full_extent, rasterize

# A "representative" dataset per plan.md's Performance Requirements gate: large
# enough that a naive per-face vector render would be noticeably slow, small
# enough to keep this test fast. research.md §4 targets well under 1s for
# pan/zoom re-aggregation; this asserts a generous 3s ceiling (matching SC-002)
# to stay robust on slower CI machines while still catching a real regression.
#
# Note: datashader's polygon aggregation is numba-jit-compiled, so the *first*
# call in a process pays a one-time ~1.2s compilation cost; every subsequent
# call on the same process (i.e. every pan/zoom after the app's first render)
# takes ~5ms. This test's budget accounts for that one-time cost; the app does
# not currently pre-warm the JIT at startup (a reasonable future optimization
# if the first-plot latency ever becomes a concern in practice).
_GRID_SIDE = 60  # 3,600 faces
_PERFORMANCE_BUDGET_SECONDS = 3.0


def _make_large_face_vertices(side: int) -> list:
    faces = []
    for i in range(side):
        for j in range(side):
            x0, y0 = float(i), float(j)
            x1, y1 = x0 + 1.0, y0 + 1.0
            faces.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    return faces


@pytest.fixture(scope="module")
def large_dataset() -> Dataset:
    grid = ux.Grid.from_face_vertices(_make_large_face_vertices(_GRID_SIDE), latlon=True)
    n_face = grid.n_face
    rng = np.random.default_rng(0)
    xrds = xr.Dataset({"temperature": (("n_face",), rng.random(n_face).astype("float32"))})
    uxds = ux.UxDataset(xrds, uxgrid=grid)
    variable = Variable(name="temperature", display_name="temperature", has_time_dimension=False)
    return Dataset(
        source_paths=[],
        label="synthetic-large",
        uxds=uxds,
        variables=[variable],
        time_steps=[],
        time_dim=None,
    )


def test_rasterize_meets_performance_budget_on_representative_dataset(large_dataset):
    from uxview.data.models import TimeStep

    x_range, y_range = full_extent(large_dataset, "PlateCarree")
    request = RasterRequest(
        dataset=large_dataset,
        variable=large_dataset.variables[0],
        time_step=TimeStep(index=0, label="single"),
        x_range=x_range,
        y_range=y_range,
        plot_width=800,
        plot_height=600,
        colormap="viridis",
        projection="PlateCarree",
    )

    start = time.perf_counter()
    result = rasterize(request)
    elapsed = time.perf_counter() - start

    assert not result.image.isNull()
    assert elapsed < _PERFORMANCE_BUDGET_SECONDS, (
        f"rasterize() took {elapsed:.2f}s for a {_GRID_SIDE * _GRID_SIDE}-face "
        f"dataset, exceeding the {_PERFORMANCE_BUDGET_SECONDS}s budget"
    )
