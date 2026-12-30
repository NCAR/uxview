from __future__ import annotations

import math

from PySide6.QtGui import QImage

from uxview.render.colorbar import render_colorbar


def test_render_colorbar_produces_correctly_sized_image():
    image = render_colorbar("viridis", (0.0, 100.0), width_px=110, height_px=300)

    assert isinstance(image, QImage)
    assert image.width() == 110
    assert image.height() == 300
    assert not image.isNull()


def test_render_colorbar_is_blank_for_nan_value_range():
    image = render_colorbar("viridis", (math.nan, math.nan), width_px=50, height_px=200)

    assert not image.isNull()
    assert image.width() == 50
    assert image.height() == 200
    # Fully transparent -- nothing meaningful to show.
    assert image.pixelColor(image.width() // 2, image.height() // 2).alpha() == 0


def test_render_colorbar_handles_degenerate_equal_min_max_without_raising():
    image = render_colorbar("viridis", (42.0, 42.0), width_px=110, height_px=300)

    assert not image.isNull()


def test_render_colorbar_differs_between_colormaps():
    viridis_image = render_colorbar("viridis", (0.0, 100.0), width_px=110, height_px=300)
    plasma_image = render_colorbar("plasma", (0.0, 100.0), width_px=110, height_px=300)

    assert viridis_image.constBits().tobytes() != plasma_image.constBits().tobytes()


def test_colorbar_extend_arrows_change_the_image():
    plain = render_colorbar("viridis", (0.0, 10.0), 110, 300)
    extended = render_colorbar("viridis", (0.0, 10.0), 110, 300, extend="both")

    assert plain.size() == extended.size()
    assert plain.constBits().tobytes() != extended.constBits().tobytes()
