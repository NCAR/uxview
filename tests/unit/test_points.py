from __future__ import annotations

import math

import numpy as np
import pandas as pd

from uxview.data.dataset import open_dataset
from uxview.render.models import RenderMode
from uxview.render.points import build_cell_centers, build_point_frame
from uxview.render.raster import aggregate_and_shade, full_extent


def _opaque_pixel_count(image) -> int:
    from tests.data.make_polygon_golden import rgba_bytes

    alpha = np.frombuffer(rgba_bytes(image), dtype=np.uint8)[3::4]
    return int(np.count_nonzero(alpha))


def _shade_points(frame, x_range=(0.0, 10.0), y_range=(0.0, 10.0), size=50):
    return aggregate_and_shade(
        frame, RenderMode.POINTS, "v", "viridis", x_range, y_range, size, size
    )


def test_point_frame_holds_kept_centers_and_selected_time_step(
    grid_path, multi_var_multi_time_data_path
):
    dataset = open_dataset([grid_path, multi_var_multi_time_data_path])
    variable = next(v for v in dataset.variables if v.name == "temperature")
    centers = build_cell_centers(dataset, "PlateCarree")

    frame = build_point_frame(dataset, variable, dataset.time_steps[2], centers)

    assert list(frame.columns) == ["x", "y", "temperature"]
    assert len(frame) == int(centers.keep.sum())
    expected = dataset.uxds["temperature"].isel({dataset.time_dim: 2}).values[centers.keep]
    np.testing.assert_array_equal(frame["temperature"].to_numpy(), expected)


def test_each_isolated_center_fills_exactly_one_pixel():
    frame = pd.DataFrame({"x": [1.0, 5.0, 9.0], "y": [1.0, 5.0, 9.0], "v": [1.0, 2.0, 3.0]})

    result = _shade_points(frame)

    assert _opaque_pixel_count(result.image) == 3


def test_points_sharing_a_pixel_are_averaged():
    # Two points in one pixel (values 1 and 3) plus one elsewhere (value 10). A
    # distinct third value keeps the color scale non-degenerate: datashader draws
    # nothing when every visible value is identical, in either render mode.
    frame = pd.DataFrame(
        {"x": [5.01, 5.02, 9.0], "y": [5.01, 5.02, 9.0], "v": [1.0, 3.0, 10.0]}
    )

    result = _shade_points(frame)

    assert _opaque_pixel_count(result.image) == 2
    assert result.value_range == (2.0, 10.0)


def test_missing_values_are_skipped():
    frame = pd.DataFrame({"x": [2.0, 5.0, 8.0], "y": [2.0, 5.0, 8.0], "v": [math.nan, 5.0, 7.0]})

    result = _shade_points(frame)

    assert result.value_range == (5.0, 7.0)
    assert _opaque_pixel_count(result.image) == 2


def test_empty_and_all_missing_frames_render_blank_without_raising():
    empty = pd.DataFrame({"x": [], "y": [], "v": []}, dtype="float64")
    all_missing = pd.DataFrame({"x": [2.0], "y": [2.0], "v": [math.nan]})

    for frame in (empty, all_missing):
        result = _shade_points(frame)
        assert all(math.isnan(bound) for bound in result.value_range)
        assert _opaque_pixel_count(result.image) == 0


def test_point_mode_full_extent_is_the_bounds_of_the_centers(global_grid_dataset):
    centers = build_cell_centers(global_grid_dataset, "Robinson")

    x_range, y_range = full_extent(global_grid_dataset, "Robinson", RenderMode.POINTS, centers)

    assert x_range == (float(centers.x.min()), float(centers.x.max()))
    assert y_range == (float(centers.y.min()), float(centers.y.max()))
