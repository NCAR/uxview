"""Fixed colormap range (bug: fixed-colormap-range).

The color scale comes from one (variable, time step) slice of the raw data, not
from whatever cells happen to be in view, so zoom and pan never change colors.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from tests.data.grids import make_global_dataset
from tests.data.make_polygon_golden import rgba_bytes
from uxview.data.dataset import open_dataset, slice_value_range
from uxview.render.models import RenderMode
from uxview.render.raster import aggregate_and_shade


def _pixels(image) -> np.ndarray:
    return np.frombuffer(rgba_bytes(image), dtype=np.uint8).reshape(
        image.height(), image.width(), 4
    )


def _opaque_colors(image) -> list[tuple[int, ...]]:
    pixels = _pixels(image).reshape(-1, 4)
    return [tuple(p) for p in pixels[pixels[:, 3] > 0]]


def _shade(frame, x_range, value_range, size=20):
    return aggregate_and_shade(
        frame,
        RenderMode.POINTS,
        "v",
        "viridis",
        x_range,
        (0.0, 10.0),
        size,
        size,
        value_range=value_range,
    )


def test_slice_range_covers_all_cells_of_the_selected_time_step(
    grid_path, multi_var_multi_time_data_path
):
    dataset = open_dataset([grid_path, multi_var_multi_time_data_path])
    variable = next(v for v in dataset.variables if v.name == "temperature")

    value_range = slice_value_range(dataset, variable, dataset.time_steps[1])

    values = dataset.uxds["temperature"].isel({dataset.time_dim: 1}).values
    assert value_range == (float(values.min()), float(values.max()))


def test_slice_range_ignores_missing_values():
    dataset = make_global_dataset(30.0)  # 72 cells, v = cell index
    dataset.uxds["v"].values[:] = np.where(np.arange(72) % 2 == 0, np.nan, np.arange(72))

    assert slice_value_range(dataset, dataset.variables[0], dataset.time_steps[0]) == (1.0, 71.0)


def test_slice_range_of_all_missing_data_is_nan():
    dataset = make_global_dataset(30.0)
    dataset.uxds["v"].values[:] = np.nan

    low, high = slice_value_range(dataset, dataset.variables[0], dataset.time_steps[0])
    assert math.isnan(low) and math.isnan(high)


def test_fixed_range_is_reported_and_colors_do_not_depend_on_the_view():
    # One point (value 5) plus a far-away point (value 9) that is only in the
    # wider view. A per-view stretch would recolor the value-5 point; a fixed
    # range must not.
    frame = pd.DataFrame({"x": [2.0, 9.0], "y": [5.0, 5.0], "v": [5.0, 9.0]})

    wide = _shade(frame, (0.0, 10.0), value_range=(0.0, 10.0))
    narrow = _shade(frame, (0.0, 4.0), value_range=(0.0, 10.0))

    assert wide.value_range == narrow.value_range == (0.0, 10.0)
    wide_colors = set(_opaque_colors(wide.image))
    (narrow_color,) = _opaque_colors(narrow.image)
    assert narrow_color in wide_colors


def test_values_outside_the_fixed_range_are_clamped_and_flagged():
    frame = pd.DataFrame({"x": [2.0, 8.0], "y": [5.0, 5.0], "v": [10.0, 25.0]})

    result = _shade(frame, (0.0, 10.0), value_range=(0.0, 10.0))

    colors = _opaque_colors(result.image)
    assert len(colors) == 2
    assert len(set(colors)) == 1  # 25 is drawn in the same end color as 10
    assert result.extend == "max"


def test_no_clamping_flag_when_values_fit_the_range():
    frame = pd.DataFrame({"x": [2.0, 8.0], "y": [5.0, 5.0], "v": [1.0, 9.0]})

    assert _shade(frame, (0.0, 10.0), value_range=(0.0, 10.0)).extend == "neither"


def test_constant_fixed_range_still_draws_the_data():
    frame = pd.DataFrame({"x": [2.0], "y": [5.0], "v": [5.0]})

    result = _shade(frame, (0.0, 10.0), value_range=(5.0, 5.0))

    assert len(_opaque_colors(result.image)) == 1
