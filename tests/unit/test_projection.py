from __future__ import annotations

import cartopy.crs as ccrs
import pytest

from uxview.render.projection import COMMON_PROJECTIONS, DEFAULT_PROJECTION, get_projection


def test_default_projection_is_plate_carree():
    assert DEFAULT_PROJECTION == "PlateCarree"
    assert DEFAULT_PROJECTION in COMMON_PROJECTIONS


@pytest.mark.parametrize("name", COMMON_PROJECTIONS)
def test_get_projection_returns_a_real_cartopy_projection(name):
    projection = get_projection(name)

    assert isinstance(projection, ccrs.Projection)


def test_get_projection_returns_a_fresh_instance_each_call():
    first = get_projection("Robinson")
    second = get_projection("Robinson")

    assert first is not second
