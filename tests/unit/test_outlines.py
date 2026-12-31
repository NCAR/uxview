"""Bundled continent outlines: loading, projection and detail level (feature 004,
contracts/overlays.md section 2)."""

from __future__ import annotations

import socket

import cartopy.crs as ccrs
import numpy as np
import pytest
import shapely

from uxview.render.outlines import (
    DETAIL_ZOOM,
    OutlineLevel,
    ProjectedOutlines,
    draw_outlines,
    load_outlines,
    project_lines,
    project_outlines,
)
from uxview.render.projection import COMMON_PROJECTIONS, get_projection


def _coords(geometries) -> np.ndarray:
    return shapely.get_coordinates(np.asarray(geometries))


def _num_points(geometries) -> int:
    return int(shapely.get_num_coordinates(np.asarray(geometries)).sum())


# -- Loading (T005) -----------------------------------------------------------


@pytest.mark.parametrize("level", list(OutlineLevel))
def test_load_outlines_returns_lonlat_linestrings(level):
    lines = load_outlines(level)
    assert len(lines) > 0
    assert set(lines.geom_type) == {"LineString"}
    coords = _coords(lines.values)
    assert np.isfinite(coords).all()
    assert coords[:, 0].min() >= -180 - 1e-6 and coords[:, 0].max() <= 180 + 1e-6
    assert coords[:, 1].min() >= -90 and coords[:, 1].max() <= 90


def test_coarse_level_has_fewer_points_than_detailed():
    assert _num_points(load_outlines(OutlineLevel.COARSE).values) < _num_points(
        load_outlines(OutlineLevel.DETAILED).values
    )


def test_load_outlines_is_cached():
    assert load_outlines(OutlineLevel.COARSE) is load_outlines(OutlineLevel.COARSE)


def test_load_outlines_needs_no_download_or_network(monkeypatch):
    """FR-009 / SC-005: outlines come from the installed package only."""
    import cartopy.io.shapereader

    def refuse(*args, **kwargs):
        raise AssertionError("outline loading must not download or open a connection")

    monkeypatch.setattr(cartopy.io.shapereader, "natural_earth", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    load_outlines.cache_clear()
    try:
        for level in OutlineLevel:
            assert len(load_outlines(level)) > 0
    finally:
        load_outlines.cache_clear()


# -- Projection (T006) --------------------------------------------------------


@pytest.fixture(scope="module", params=COMMON_PROJECTIONS)
def projected(request) -> ProjectedOutlines:
    return project_outlines(request.param)


def test_projected_outlines_are_finite_lines_with_no_map_crossing_segments(projected):
    assert projected.projection in COMMON_PROJECTIONS
    assert projected.full_width > 0
    for frame in (projected.coarse, projected.detailed):
        geoms = frame.geometry.values
        assert len(geoms) > 0
        assert (shapely.get_num_coordinates(np.asarray(geoms)) >= 2).all()
        coords, index = shapely.get_coordinates(np.asarray(geoms), return_index=True)
        assert np.isfinite(coords).all()
        same_line = index[1:] == index[:-1]
        dx = np.abs(np.diff(coords[:, 0]))[same_line]
        # FR-008: no segment streaks across the map (e.g. at the 180-degree meridian).
        assert dx.max() <= projected.full_width / 2


def test_orthographic_draws_only_the_visible_side():
    """US2 scenario 4: the far side of the globe is dropped, nothing lies off the disk."""
    projected = project_outlines("Orthographic")
    for level, frame in ((OutlineLevel.COARSE, projected.coarse),
                         (OutlineLevel.DETAILED, projected.detailed)):
        assert _num_points(frame.geometry.values) < _num_points(load_outlines(level).values)
        coords = _coords(frame.geometry.values)
        # Nothing lies outside the globe's disk (radius: the semi-major axis;
        # cartopy's x_limits are a slightly smaller approximation of it).
        radius = get_projection("Orthographic").globe.semimajor_axis
        assert np.hypot(coords[:, 0], coords[:, 1]).max() <= radius + 1.0


@pytest.mark.parametrize("name", COMMON_PROJECTIONS)
def test_outlines_use_the_same_transform_as_the_data(name):
    """SC-002: outlines line up with the data because both use cartopy's
    `transform_points` from PlateCarree, as UXarray's `to_geodataframe` does."""
    lon = np.array([10.0, 11.0, 12.5])
    lat = np.array([20.0, 21.0, 19.0])
    line = shapely.linestrings(np.column_stack([lon, lat]))
    expected = get_projection(name).transform_points(ccrs.PlateCarree(), lon, lat)[:, :2]
    got = shapely.get_coordinates(project_lines(np.array([line]), name))
    np.testing.assert_allclose(got, expected)


def test_project_lines_splits_at_points_off_the_globe():
    """A line running from the visible side over the horizon keeps only its
    visible run; a line entirely on the far side disappears."""
    crossing = shapely.linestrings([(0.0, 0.0), (45.0, 0.0), (135.0, 0.0), (170.0, 0.0)])
    hidden = shapely.linestrings([(150.0, 0.0), (170.0, 10.0)])
    out = project_lines(np.array([crossing, hidden]), "Orthographic")
    assert len(out) == 1
    assert shapely.get_num_coordinates(out[0]) == 2


# -- Detail level (T007) ------------------------------------------------------


def test_detail_zoom_is_two():
    assert DETAIL_ZOOM == 2.0


def test_for_view_switches_to_detailed_at_detail_zoom():
    projected = project_outlines("PlateCarree")
    width = projected.full_width
    assert projected.for_view((0.0, width)) is projected.coarse
    assert projected.for_view((0.0, width / DETAIL_ZOOM * 1.01)) is projected.coarse
    assert projected.for_view((0.0, width / DETAIL_ZOOM)) is projected.detailed
    assert projected.for_view((0.0, width / 100)) is projected.detailed


# -- Drawing ------------------------------------------------------------------


def test_draw_outlines_view_with_no_lines_is_fully_transparent():
    """A view over open ocean (mid-Pacific) gets an empty layer, not an error."""
    projected = project_outlines("PlateCarree")
    layer = draw_outlines(projected, (-150.0, -149.0), (-20.0, -19.5), 40, 20)
    assert layer.size == (40, 20)
    assert np.asarray(layer)[..., 3].max() == 0


def test_draw_outlines_draws_coasts_in_a_global_view():
    projected = project_outlines("PlateCarree")
    layer = np.asarray(draw_outlines(projected, (-180.0, 180.0), (-90.0, 90.0), 360, 180))
    drawn = layer[..., 3] > 0
    assert drawn.sum() > 1000
    assert (layer[drawn] == [0, 0, 0, 255]).all()
