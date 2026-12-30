from __future__ import annotations

import json
import math

import pytest
from PySide6.QtGui import QImage

from uxview.data.dataset import open_dataset
from uxview.render.models import RasterRequest
from uxview.render.raster import full_extent, rasterize


def _dataset(grid_path, multi_var_multi_time_data_path):
    return open_dataset([grid_path, multi_var_multi_time_data_path])


def test_rasterize_produces_correctly_sized_qimage(grid_path, multi_var_multi_time_data_path):
    dataset = _dataset(grid_path, multi_var_multi_time_data_path)
    variable = next(v for v in dataset.variables if v.name == "temperature")
    x_range, y_range = full_extent(dataset, "PlateCarree")

    request = RasterRequest(
        dataset=dataset,
        variable=variable,
        time_step=dataset.time_steps[0],
        x_range=x_range,
        y_range=y_range,
        plot_width=64,
        plot_height=48,
        colormap="viridis",
        projection="PlateCarree",
    )
    result = rasterize(request)

    assert isinstance(result.image, QImage)
    assert result.image.width() == 64
    assert result.image.height() == 48
    assert not result.image.isNull()


def test_rasterize_echoes_request_extent(grid_path, multi_var_multi_time_data_path):
    dataset = _dataset(grid_path, multi_var_multi_time_data_path)
    variable = dataset.variables[0]
    x_range, y_range = full_extent(dataset, "PlateCarree")

    request = RasterRequest(
        dataset=dataset,
        variable=variable,
        time_step=dataset.time_steps[0],
        x_range=x_range,
        y_range=y_range,
        plot_width=32,
        plot_height=32,
        colormap="viridis",
        projection="PlateCarree",
    )
    result = rasterize(request)

    assert result.x_range == x_range
    assert result.y_range == y_range


def test_rasterize_out_of_range_view_does_not_raise_and_is_blank(
    grid_path, multi_var_multi_time_data_path
):
    dataset = _dataset(grid_path, multi_var_multi_time_data_path)
    variable = dataset.variables[0]

    request = RasterRequest(
        dataset=dataset,
        variable=variable,
        time_step=dataset.time_steps[0],
        x_range=(10_000.0, 10_001.0),
        y_range=(10_000.0, 10_001.0),
        plot_width=16,
        plot_height=16,
        colormap="viridis",
        projection="PlateCarree",
    )
    result = rasterize(request)

    assert not result.image.isNull()
    assert math.isnan(result.value_range[0])
    assert math.isnan(result.value_range[1])


def test_rasterize_different_time_steps_yield_different_images(
    grid_path, multi_var_multi_time_data_path
):
    dataset = _dataset(grid_path, multi_var_multi_time_data_path)
    variable = next(v for v in dataset.variables if v.name == "temperature")
    x_range, y_range = full_extent(dataset, "PlateCarree")

    def render(time_step):
        request = RasterRequest(
            dataset=dataset,
            variable=variable,
            time_step=time_step,
            x_range=x_range,
            y_range=y_range,
            plot_width=32,
            plot_height=32,
            colormap="viridis",
            projection="PlateCarree",
        )
        return rasterize(request)

    result_a = render(dataset.time_steps[0])
    result_b = render(dataset.time_steps[1])

    assert result_a.image.constBits().tobytes() != result_b.image.constBits().tobytes()


def test_rasterize_works_with_mpas_style_time_dimension_name(grid_path, mpas_style_data_path):
    """Regression test for the "Time" (capital-T, MPAS convention) dimension
    name: rasterize() must isel() on whatever dataset.time_dim actually is."""
    dataset = open_dataset([grid_path, mpas_style_data_path])
    variable = dataset.variables[0]
    x_range, y_range = full_extent(dataset, "PlateCarree")

    request = RasterRequest(
        dataset=dataset,
        variable=variable,
        time_step=dataset.time_steps[1],
        x_range=x_range,
        y_range=y_range,
        plot_width=32,
        plot_height=32,
        colormap="viridis",
        projection="PlateCarree",
    )
    result = rasterize(request)

    assert not result.image.isNull()


@pytest.mark.parametrize("projection", ["PlateCarree", "Orthographic"])
def test_polygon_render_matches_pre_feature_golden_image(projection):
    """SC-004: polygon mode is byte-identical to the pre-feature render.

    The golden PNGs were rendered at the commit before point mode existed (see
    tests/data/make_polygon_golden.py). Pixel output can drift with a different
    datashader/numba/matplotlib build or CPU, so the byte comparison only runs in
    the environment the goldens were made in; the value range is checked anywhere.
    """
    from tests.data import make_polygon_golden as golden

    expected = json.loads(golden.GOLDEN_JSON.read_text())
    result = golden.render(projection)

    expected_lo, expected_hi = expected["value_ranges"][projection]
    assert math.isclose(result.value_range[0], expected_lo, rel_tol=1e-6)
    assert math.isclose(result.value_range[1], expected_hi, rel_tol=1e-6)

    if golden.environment() != expected["environment"]:
        pytest.skip(
            f"golden images were made with {expected['environment']}, this is "
            f"{golden.environment()}; regenerate by checking out the pre-feature commit "
            "and running `python -m tests.data.make_polygon_golden`"
        )
    expected_image = QImage(str(golden.golden_image_path(projection)))
    assert golden.rgba_bytes(result.image) == golden.rgba_bytes(expected_image)
