from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import shapely
from PySide6.QtGui import QImage

from uxview.data.dataset import open_dataset
from uxview.render.models import RasterRequest, RenderMode, ZoomRasterRequest
from uxview.render.outlines import ProjectedOutlines
from uxview.render.points import build_cell_centers
from uxview.render.projection import COMMON_PROJECTIONS, get_projection
from uxview.render.raster import RasterEngine, full_extent, rasterize


def test_result_extent_and_size_match_request(grid_path, multi_var_multi_time_data_path):
    dataset = open_dataset([grid_path, multi_var_multi_time_data_path])
    variable = dataset.variables[0]
    x_range, y_range = full_extent(dataset, "PlateCarree")

    request = RasterRequest(
        dataset=dataset,
        variable=variable,
        time_step=dataset.time_steps[0],
        x_range=x_range,
        y_range=y_range,
        plot_width=40,
        plot_height=20,
        colormap="viridis",
        projection="PlateCarree",
    )
    result = rasterize(request)

    assert result.x_range == x_range
    assert result.y_range == y_range
    assert (result.image.width(), result.image.height()) == (40, 20)


def test_empty_view_never_raises(grid_path, multi_var_multi_time_data_path):
    dataset = open_dataset([grid_path, multi_var_multi_time_data_path])
    variable = dataset.variables[0]

    request = RasterRequest(
        dataset=dataset,
        variable=variable,
        time_step=dataset.time_steps[0],
        x_range=(1e6, 1e6 + 1),
        y_range=(1e6, 1e6 + 1),
        plot_width=8,
        plot_height=8,
        colormap="viridis",
        projection="PlateCarree",
    )

    # Must not raise -- contracts/raster-engine.md
    rasterize(request)


@pytest.mark.parametrize("projection", COMMON_PROJECTIONS)
def test_point_cells_match_polygon_cells(global_grid_dataset, projection):
    """FR-003 / Clarification Q2: point mode draws exactly the cells polygon mode
    draws, for every registered projection (contracts/raster-engine.md)."""
    centers = build_cell_centers(global_grid_dataset, projection)
    gdf = global_grid_dataset.uxds["v"].to_geodataframe(
        periodic_elements="exclude", projection=get_projection(projection)
    )
    # `v` is the cell index, so the polygon frame's unique values are its cell set
    # (uxarray may list a polygon more than once; see research.md section 7).
    polygon_cells = set(np.unique(np.asarray(gdf["v"])).astype(int).tolist())

    assert set(np.flatnonzero(centers.keep).tolist()) == polygon_cells
    assert centers.projection == projection
    assert len(centers.x) == len(centers.y) == int(centers.keep.sum())
    assert np.all(np.isfinite(centers.x)) and np.all(np.isfinite(centers.y))


@pytest.mark.parametrize(
    ("projection", "expected"), [("PlateCarree", 2556), ("Orthographic", 1296)]
)
def test_point_cell_counts_match_research(global_grid_dataset, projection, expected):
    assert int(build_cell_centers(global_grid_dataset, projection).keep.sum()) == expected


@pytest.mark.parametrize("with_outlines", [True, False])
def test_engine_draws_outlines_off_the_gui_thread(qtbot, with_outlines):
    """Feature 004 (contracts/overlays.md section 4): a ZoomRasterRequest carries
    the outlines to the background job; without them (the default) none are drawn."""
    frame = pd.DataFrame({"x": [1.0, 5.0], "y": [1.0, 4.0], "v": [0.0, 1.0]})
    line = gpd.GeoDataFrame(geometry=[shapely.LineString([(0.0, 2.5), (10.0, 2.5)])])
    outlines = ProjectedOutlines(projection="test", coarse=line, detailed=line, full_width=10.0)
    kwargs = {"outlines": outlines} if with_outlines else {}
    request = ZoomRasterRequest(
        frame=frame, render_mode=RenderMode.POINTS, variable_name="v", colormap="viridis",
        x_range=(0.0, 10.0), y_range=(0.0, 5.0), plot_width=20, plot_height=10,
        value_range=(0.0, 1.0), **kwargs,
    )
    engine = RasterEngine()
    with qtbot.waitSignal(engine.result_ready, timeout=10_000) as blocker:
        engine.submit(request)
    image = blocker.args[0].image.convertToFormat(QImage.Format.Format_RGBA8888)
    pixels = np.frombuffer(bytes(image.constBits()), np.uint8).reshape(10, -1)[:, :80]
    black = np.all(pixels.reshape(10, 20, 4) == [0, 0, 0, 255], axis=-1).sum()
    assert (black >= 15) if with_outlines else (black == 0)
