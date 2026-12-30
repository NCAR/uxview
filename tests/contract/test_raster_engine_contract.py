from __future__ import annotations

from uxview.data.dataset import open_dataset
from uxview.render.models import RasterRequest
from uxview.render.raster import full_extent, rasterize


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
