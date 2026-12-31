"""Overlays menu and continent outlines in the running window (feature 004)."""

from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

import uxview.main_window as main_window_module
from uxview.main_window import MainWindow
from uxview.render.models import RenderMode


def _rgba(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    rows = np.frombuffer(bytes(image.constBits()), np.uint8).reshape(
        image.height(), image.bytesPerLine()
    )
    return rows[:, : image.width() * 4].reshape(image.height(), image.width(), 4)


def _outline_pixel_count(window: MainWindow) -> int:
    """Opaque black pixels in the displayed plot. No built-in colormap used here
    (viridis) contains pure black, so these can only be outline pixels."""
    item = window._plot_view._pixmap_item
    assert item is not None, "nothing displayed yet"
    pixels = _rgba(item.pixmap().toImage())
    return int(np.all(pixels == [0, 0, 0, 255], axis=-1).sum())


def _window(qtbot, **kwargs) -> MainWindow:
    window = MainWindow(**kwargs)
    qtbot.addWidget(window)
    window.resize(500, 350)
    window.show()
    return window


def _open_global(window: MainWindow, monkeypatch, dataset) -> None:
    monkeypatch.setattr(main_window_module, "open_dataset", lambda paths: dataset)
    window.open_paths([])


# -- User Story 1 (T010) ------------------------------------------------------


def test_menu_bar_has_file_then_overlays(qtbot):
    window = _window(qtbot)
    assert [action.text() for action in window.menuBar().actions()] == ["&File", "&Overlays"]


@pytest.mark.parametrize("render_mode", [RenderMode.POLYGONS, RenderMode.POINTS])
def test_continental_boundaries_is_checked_at_start(qtbot, render_mode):
    """FR-002, FR-003: one checkable item, on at every start."""
    window = _window(qtbot, render_mode=render_mode)
    assert window._overlays_menu.title() == "&Overlays"
    actions = window._overlays_menu.actions()
    assert [action.text() for action in actions] == ["&Continental Boundaries"]
    assert actions[0].isCheckable()
    assert actions[0].isChecked()


def test_default_plot_shows_outlines(qtbot, monkeypatch, global_grid_dataset):
    """US1 / FR-004: the first plot has outlines without the user doing anything."""
    window = _window(qtbot)
    _open_global(window, monkeypatch, global_grid_dataset)
    assert _outline_pixel_count(window) > 0


def test_plot_opened_with_outlines_unchecked_has_none(qtbot, monkeypatch, global_grid_dataset):
    window = _window(qtbot)
    window._outlines_action.setChecked(False)
    _open_global(window, monkeypatch, global_grid_dataset)
    assert _outline_pixel_count(window) == 0


# -- User Story 2 (T014) ------------------------------------------------------


def _record_submits(window: MainWindow, monkeypatch) -> list:
    """Record every ZoomRasterRequest the window sends to its background engine."""
    requests: list = []
    real_submit = window._raster_engine.submit

    def recording_submit(request):
        requests.append(request)
        real_submit(request)

    monkeypatch.setattr(window._raster_engine, "submit", recording_submit)
    return requests


def _count_projections(monkeypatch) -> list[str]:
    calls: list[str] = []
    real = main_window_module.project_outlines

    def counting(projection):
        calls.append(projection)
        return real(projection)

    monkeypatch.setattr(main_window_module, "project_outlines", counting)
    return calls


def _zoom_in(qtbot, window: MainWindow) -> None:
    (x0, x1), (y0, y1) = window._plot_view.current_extent
    qx, qy = (x1 - x0) / 8, (y1 - y0) / 8
    size = window._plot_view.viewport().size()
    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=10_000):
        window._plot_view.viewport_changed.emit(
            (x0 + qx, x1 - qx), (y0 + qy, y1 - qy), size.width(), size.height()
        )


def test_zoom_and_pan_requests_carry_the_outlines(qtbot, monkeypatch, global_grid_dataset):
    """FR-006: the background pan/zoom redraw draws the outlines too."""
    window = _window(qtbot)
    _open_global(window, monkeypatch, global_grid_dataset)
    requests = _record_submits(window, monkeypatch)

    _zoom_in(qtbot, window)

    assert requests[-1].outlines is window._projected_outlines
    assert requests[-1].outlines is not None
    assert _outline_pixel_count(window) > 0


@pytest.mark.parametrize("projection", ["Robinson", "Orthographic"])
def test_outlines_follow_a_projection_change(qtbot, monkeypatch, global_grid_dataset, projection):
    """US2 scenarios 2 and 4."""
    window = _window(qtbot)
    _open_global(window, monkeypatch, global_grid_dataset)

    window._projection_selector._combo.setCurrentText(projection)

    assert window._projected_outlines is not None
    assert window._projected_outlines.projection == projection
    assert _outline_pixel_count(window) > 0


def test_outlines_survive_mode_variable_time_and_colormap_changes(
    qtbot, monkeypatch, global_grid_dataset
):
    """US2 scenario 3."""
    window = _window(qtbot)
    _open_global(window, monkeypatch, global_grid_dataset)

    window._render_mode_selector._combo.setCurrentText("Points")
    assert _outline_pixel_count(window) > 0
    window._on_variable_changed(1)
    assert _outline_pixel_count(window) > 0
    window._on_time_step_changed(0)
    assert _outline_pixel_count(window) > 0
    window._colormap_selector._combo.setCurrentText("plasma")
    assert _outline_pixel_count(window) > 0


def test_outlines_are_projected_once_per_projection(qtbot, monkeypatch, global_grid_dataset):
    """Projecting is main-thread work; it must not repeat on every redraw."""
    calls = _count_projections(monkeypatch)
    window = _window(qtbot)
    _open_global(window, monkeypatch, global_grid_dataset)
    assert calls == ["PlateCarree"]

    window._render_mode_selector._combo.setCurrentText("Points")
    window._on_variable_changed(1)
    window._on_time_step_changed(0)
    window._colormap_selector._combo.setCurrentText("plasma")
    _zoom_in(qtbot, window)
    assert calls == ["PlateCarree"]

    window._projection_selector._combo.setCurrentText("Robinson")
    _zoom_in(qtbot, window)
    assert calls == ["PlateCarree", "Robinson"]


# -- User Story 3 (T017) ------------------------------------------------------


def _count_frame_builds(monkeypatch) -> dict[str, int]:
    counts = {"builds": 0}
    for name in ("build_geodataframe", "build_point_frame"):
        real = getattr(main_window_module, name)

        def counting(*args, _real=real, **kwargs):
            counts["builds"] += 1
            return _real(*args, **kwargs)

        monkeypatch.setattr(main_window_module, name, counting)
    return counts


def _toggle(qtbot, window: MainWindow, checked: bool) -> None:
    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=10_000):
        window._outlines_action.setChecked(checked)


@pytest.mark.parametrize("render_mode", [RenderMode.POLYGONS, RenderMode.POINTS])
def test_toggling_hides_and_shows_outlines_keeping_the_view(
    qtbot, monkeypatch, global_grid_dataset, render_mode
):
    """US3 scenarios 1-2, FR-007: same extent, no data rebuild, data unchanged."""
    window = _window(qtbot, render_mode=render_mode)
    _open_global(window, monkeypatch, global_grid_dataset)
    _zoom_in(qtbot, window)
    zoomed = window._plot_view.current_extent
    with_outlines = _rgba(window._plot_view._pixmap_item.pixmap().toImage()).copy()
    counts = _count_frame_builds(monkeypatch)

    _toggle(qtbot, window, False)

    assert _outline_pixel_count(window) == 0
    assert window._plot_view.current_extent == zoomed
    without = _rgba(window._plot_view._pixmap_item.pixmap().toImage())
    # Only the outline pixels changed: the data underneath is untouched.
    changed = np.any(with_outlines != without, axis=-1)
    assert (with_outlines[changed] == [0, 0, 0, 255]).all()

    _toggle(qtbot, window, True)

    assert _outline_pixel_count(window) > 0
    assert window._plot_view.current_extent == zoomed
    assert counts["builds"] == 0


def test_hidden_outlines_stay_hidden(qtbot, monkeypatch, global_grid_dataset):
    """US3 scenario 3: pan/zoom, projection change and a new dataset keep them off."""
    window = _window(qtbot)
    _open_global(window, monkeypatch, global_grid_dataset)
    _toggle(qtbot, window, False)

    _zoom_in(qtbot, window)
    assert _outline_pixel_count(window) == 0
    window._projection_selector._combo.setCurrentText("Robinson")
    assert _outline_pixel_count(window) == 0
    window.open_paths([])
    assert _outline_pixel_count(window) == 0
    assert not window._outlines_action.isChecked()


def test_toggling_with_no_dataset_does_nothing(qtbot, monkeypatch, global_grid_dataset):
    """Edge case: no error, no redraw; the next plot follows the final state."""
    window = _window(qtbot)
    requests = _record_submits(window, monkeypatch)

    window._outlines_action.setChecked(False)
    window._outlines_action.setChecked(True)

    assert requests == []
    _open_global(window, monkeypatch, global_grid_dataset)
    assert _outline_pixel_count(window) > 0


def test_overlays_menu_works_from_the_keyboard(qtbot):
    """FR-011: Alt+O opens Overlays; the arrow keys and Enter toggle Continental
    Boundaries. The Qt menu bar is forced (not the native macOS one) so it
    receives the keys. QTest delivers keys to a widget directly, bypassing Qt's
    shortcut map, so Alt+O is sent to the menu bar; and Qt disables single-letter
    menu mnemonics on macOS, so the item is chosen with Down + Enter."""
    window = _window(qtbot)
    window.menuBar().setNativeMenuBar(False)
    qtbot.waitExposed(window)

    qtbot.keyClick(window.menuBar(), Qt.Key.Key_O, Qt.KeyboardModifier.AltModifier)
    qtbot.waitUntil(window._overlays_menu.isVisible, timeout=2_000)
    qtbot.keyClick(window._overlays_menu, Qt.Key.Key_Down)
    qtbot.keyClick(window._overlays_menu, Qt.Key.Key_Return)

    qtbot.waitUntil(lambda: not window._outlines_action.isChecked(), timeout=2_000)
