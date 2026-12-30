from __future__ import annotations

import pytest

from uxview.widgets.plot_view import (
    compute_panned_extent,
    compute_zoomed_extent,
    fit_aspect_ratio,
)


def test_zoom_keeps_cursor_point_at_same_screen_fraction():
    x_range = (0.0, 100.0)
    y_range = (0.0, 50.0)
    width, height = 200, 100
    cursor_x, cursor_y = 150.0, 20.0  # fx=0.75, fy=0.2

    new_x_range, new_y_range = compute_zoomed_extent(
        x_range, y_range, width, height, cursor_x, cursor_y, factor=0.5
    )

    fx = cursor_x / width
    fy = cursor_y / height
    data_x_after = new_x_range[0] + fx * (new_x_range[1] - new_x_range[0])
    data_y_after = new_y_range[1] - fy * (new_y_range[1] - new_y_range[0])

    data_x_before = x_range[0] + fx * (x_range[1] - x_range[0])
    data_y_before = y_range[1] - fy * (y_range[1] - y_range[0])

    assert data_x_after == pytest.approx(data_x_before)
    assert data_y_after == pytest.approx(data_y_before)


def test_zoom_in_shrinks_span_zoom_out_grows_it():
    x_range, y_range = (0.0, 100.0), (0.0, 100.0)

    zoomed_in = compute_zoomed_extent(x_range, y_range, 100, 100, 50, 50, factor=0.5)
    zoomed_out = compute_zoomed_extent(x_range, y_range, 100, 100, 50, 50, factor=2.0)

    assert (zoomed_in[0][1] - zoomed_in[0][0]) == pytest.approx(50.0)
    assert (zoomed_out[0][1] - zoomed_out[0][0]) == pytest.approx(200.0)


def test_pan_preserves_span():
    x_range, y_range = (0.0, 100.0), (0.0, 50.0)

    new_x_range, new_y_range = compute_panned_extent(x_range, y_range, 200, 100, dx_px=20, dy_px=10)

    assert (new_x_range[1] - new_x_range[0]) == pytest.approx(x_range[1] - x_range[0])
    assert (new_y_range[1] - new_y_range[0]) == pytest.approx(y_range[1] - y_range[0])


def test_pan_by_zero_is_a_no_op():
    x_range, y_range = (0.0, 100.0), (0.0, 50.0)

    new_x_range, new_y_range = compute_panned_extent(x_range, y_range, 200, 100, dx_px=0, dy_px=0)

    assert new_x_range == pytest.approx(x_range)
    assert new_y_range == pytest.approx(y_range)


def test_fit_aspect_ratio_pads_narrower_dimension_to_match_viewport():
    # A perfect circle (Orthographic-like), 1:1 data aspect, into a 2:1 viewport.
    x_range, y_range = (-1.0, 1.0), (-1.0, 1.0)

    new_x_range, new_y_range = fit_aspect_ratio(x_range, y_range, 200, 100)

    data_width = new_x_range[1] - new_x_range[0]
    data_height = new_y_range[1] - new_y_range[0]
    assert data_width / data_height == pytest.approx(200 / 100)
    # The narrower (y) dimension of the viewport's target shape is untouched;
    # the wider (x) data dimension is padded outward, kept centered.
    assert new_y_range == pytest.approx(y_range)
    assert new_x_range[0] < x_range[0]
    assert new_x_range[1] > x_range[1]
    center_x = (new_x_range[0] + new_x_range[1]) / 2
    assert center_x == pytest.approx(0.0)


def test_fit_aspect_ratio_is_a_no_op_when_already_matching():
    x_range, y_range = (0.0, 200.0), (0.0, 100.0)

    new_x_range, new_y_range = fit_aspect_ratio(x_range, y_range, 200, 100)

    assert new_x_range == pytest.approx(x_range)
    assert new_y_range == pytest.approx(y_range)


def test_fit_aspect_ratio_pads_x_when_data_is_taller_than_viewport():
    x_range, y_range = (-1.0, 1.0), (-10.0, 10.0)

    new_x_range, new_y_range = fit_aspect_ratio(x_range, y_range, 100, 200)

    data_width = new_x_range[1] - new_x_range[0]
    data_height = new_y_range[1] - new_y_range[0]
    assert data_width / data_height == pytest.approx(100 / 200)
    assert new_y_range == pytest.approx(y_range)
