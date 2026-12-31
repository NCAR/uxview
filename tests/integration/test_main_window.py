from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox

from uxview.main_window import MainWindow
from uxview.render.models import RenderMode
from uxview.render.raster import full_extent
from uxview.widgets.plot_view import fit_aspect_ratio


def _no_op_critical(monkeypatch, calls):
    def _fake_critical(self, title, text, *args, **kwargs):
        calls.append((title, text))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "critical", _fake_critical)


def test_open_valid_dataset_shows_default_plot(qtbot, grid_path, multi_var_multi_time_data_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(400, 300)
    window.show()

    window.open_paths([grid_path, multi_var_multi_time_data_path])

    assert window._dataset is not None
    assert window._plot_view.current_extent is not None
    assert window._current_variable is not None
    assert window._current_time_step is not None


def test_opening_second_dataset_replaces_the_first(
    qtbot, grid_path, multi_var_multi_time_data_path, single_var_single_time_combined_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    window.open_paths([grid_path, multi_var_multi_time_data_path])
    first_label = window._dataset.label

    window.open_paths([single_var_single_time_combined_path])

    assert window._dataset.label != first_label
    assert [v.name for v in window._dataset.variables] == ["temperature"]


def test_opening_invalid_file_shows_error_and_preserves_prior_plot(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path, invalid_dataset_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    window.open_paths([grid_path, multi_var_multi_time_data_path])
    good_dataset = window._dataset

    calls: list[tuple[str, str]] = []
    _no_op_critical(monkeypatch, calls)

    window.open_paths([invalid_dataset_path])

    assert len(calls) == 1
    assert window._dataset is good_dataset


def test_selecting_different_variable_updates_plot_keeping_time_step(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    time_step_before = window._current_time_step
    other_index = next(
        i for i, v in enumerate(window._dataset.variables) if v != window._current_variable
    )
    window._variable_selector._combo.setCurrentIndex(other_index)

    assert window._current_variable == window._dataset.variables[other_index]
    assert window._current_time_step == time_step_before


def test_selecting_different_time_step_updates_plot_keeping_variable(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    variable_before = window._current_variable
    window._time_step_selector._combo.setCurrentIndex(1)

    assert window._current_time_step == window._dataset.time_steps[1]
    assert window._current_variable == variable_before


def test_single_time_step_dataset_disables_time_step_widget(
    qtbot, single_var_single_time_combined_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    window.open_paths([single_var_single_time_combined_path])

    assert not window._time_step_selector._combo.isEnabled()
    assert window._time_step_selector._combo.count() == 1


def test_zoom_re_renders_at_the_new_extent(qtbot, grid_path, multi_var_multi_time_data_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    full_x_range, full_y_range = window._plot_view.current_extent
    span_x = full_x_range[1] - full_x_range[0]
    span_y = full_y_range[1] - full_y_range[0]
    zoomed_x_range = (full_x_range[0] + span_x * 0.25, full_x_range[1] - span_x * 0.25)
    zoomed_y_range = (full_y_range[0] + span_y * 0.25, full_y_range[1] - span_y * 0.25)

    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=2000):
        window._plot_view.viewport_changed.emit(zoomed_x_range, zoomed_y_range, 200, 150)

    assert window._plot_view.current_extent == (zoomed_x_range, zoomed_y_range)
    assert window._plot_view.current_extent != (full_x_range, full_y_range)


def test_zooming_back_out_returns_toward_full_extent(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    full_extent = window._plot_view.current_extent
    x_range, y_range = full_extent
    span_x = x_range[1] - x_range[0]
    span_y = y_range[1] - y_range[0]
    zoomed_extent = (
        (x_range[0] + span_x * 0.25, x_range[1] - span_x * 0.25),
        (y_range[0] + span_y * 0.25, y_range[1] - span_y * 0.25),
    )

    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=2000):
        window._plot_view.viewport_changed.emit(*zoomed_extent, 200, 150)
    assert window._plot_view.current_extent != full_extent

    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=2000):
        window._plot_view.viewport_changed.emit(*full_extent, 200, 150)

    assert window._plot_view.current_extent == full_extent


def test_changing_variable_while_zoomed_in_preserves_the_zoomed_extent(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    full_x_range, full_y_range = window._plot_view.current_extent
    span_x = full_x_range[1] - full_x_range[0]
    span_y = full_y_range[1] - full_y_range[0]
    zoomed_extent = (
        (full_x_range[0] + span_x * 0.25, full_x_range[1] - span_x * 0.25),
        (full_y_range[0] + span_y * 0.25, full_y_range[1] - span_y * 0.25),
    )

    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=2000):
        window._plot_view.viewport_changed.emit(*zoomed_extent, 200, 150)

    other_index = next(
        i for i, v in enumerate(window._dataset.variables) if v != window._current_variable
    )
    window._variable_selector._combo.setCurrentIndex(other_index)

    assert window._plot_view.current_extent == zoomed_extent


def test_open_combined_menu_action_opens_a_single_selected_file(
    qtbot, monkeypatch, single_var_single_time_combined_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        lambda *a, **k: (str(single_var_single_time_combined_path), ""),
    )

    window._prompt_open_combined()

    assert window._dataset is not None
    assert [v.name for v in window._dataset.variables] == ["temperature"]


def test_open_combined_menu_action_does_nothing_if_dialog_is_cancelled(qtbot, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: ("", ""))

    window._prompt_open_combined()

    assert window._dataset is None


def test_open_grid_and_data_menu_action_uses_grid_file_first_regardless_of_dialog_order(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(grid_path), ""))
    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *a, **k: ([str(multi_var_multi_time_data_path)], ""),
    )

    window._prompt_open_grid_and_data()

    assert window._dataset is not None
    assert set(window._dataset.source_paths) == {grid_path, multi_var_multi_time_data_path}
    assert {v.name for v in window._dataset.variables} == {"temperature", "pressure"}


def test_open_grid_and_data_menu_action_does_nothing_if_grid_dialog_is_cancelled(
    qtbot, monkeypatch
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: ("", ""))
    calls = []
    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *a, **k: (calls.append(1), ([], ""))[1],
    )

    window._prompt_open_grid_and_data()

    assert window._dataset is None
    assert calls == []


def test_selecting_a_colormap_updates_plot_and_colorbar(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    plot_before = window._plot_view._pixmap_item.pixmap().toImage().constBits().tobytes()
    colorbar_before = window._colorbar_view.pixmap().toImage().constBits().tobytes()

    window._colormap_selector._combo.setCurrentText("plasma")

    assert window._current_colormap == "plasma"
    plot_after = window._plot_view._pixmap_item.pixmap().toImage().constBits().tobytes()
    colorbar_after = window._colorbar_view.pixmap().toImage().constBits().tobytes()
    assert plot_after != plot_before
    assert colorbar_after != colorbar_before


def test_colorbar_is_populated_after_opening_a_dataset(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    window.open_paths([grid_path, multi_var_multi_time_data_path])

    pixmap = window._colorbar_view.pixmap()
    assert pixmap is not None
    assert not pixmap.isNull()


def _record_colorbar_ranges(monkeypatch) -> list[tuple[float, float]]:
    """Record the value range handed to every colorbar render."""
    import uxview.main_window as main_window_module

    ranges: list[tuple[float, float]] = []
    real_render_colorbar = main_window_module.render_colorbar

    def _recording(cmap_name, value_range, *args, **kwargs):
        ranges.append(tuple(value_range))
        return real_render_colorbar(cmap_name, value_range, *args, **kwargs)

    monkeypatch.setattr(main_window_module, "render_colorbar", _recording)
    return ranges


def _slice_range(window, variable_name: str, time_index: int) -> tuple[float, float]:
    da = window._dataset.uxds[variable_name]
    if window._dataset.time_dim in da.dims:
        da = da.isel({window._dataset.time_dim: time_index})
    return (float(da.values.min()), float(da.values.max()))


def _open_recording(qtbot, monkeypatch, *paths):
    ranges = _record_colorbar_ranges(monkeypatch)
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths(list(paths))
    return window, ranges


def test_colorbar_range_stays_fixed_when_zooming_into_one_cell(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path
):
    window, ranges = _open_recording(qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path)
    initial = _slice_range(window, "temperature", 0)
    assert ranges[-1] == initial

    # The conftest.py grid has one face exactly covering x:[0,10], y:[0,10]; a
    # view inside it used to collapse the color scale to that one cell's value.
    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=2000) as blocker:
        window._plot_view.viewport_changed.emit((0.5, 9.5), (0.5, 9.5), 200, 150)
    (result,) = blocker.args

    assert result.value_range == initial
    assert ranges[-1] == initial


def test_colorbar_range_stays_fixed_across_pan_time_step_colormap_and_projection(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path
):
    window, ranges = _open_recording(qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path)
    initial = _slice_range(window, "temperature", 0)
    assert _slice_range(window, "temperature", 2) != initial  # random data differs

    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=2000):
        viewport = window._plot_view.viewport()
        qtbot.mousePress(viewport, Qt.MouseButton.LeftButton, pos=QPoint(100, 75))
        qtbot.mouseMove(viewport, pos=QPoint(130, 75))
        qtbot.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=QPoint(130, 75))
    assert ranges[-1] == initial

    window._time_step_selector._combo.setCurrentIndex(2)
    assert ranges[-1] == initial
    window._colormap_selector._combo.setCurrentText("plasma")
    assert ranges[-1] == initial
    window._projection_selector._combo.setCurrentText("Robinson")
    assert ranges[-1] == initial
    window._render_mode_selector._combo.setCurrentText("Points")
    assert ranges[-1] == initial


def test_each_variable_keeps_its_own_range(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path
):
    window, ranges = _open_recording(qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path)
    first = window._current_variable.name
    first_range = ranges[-1]

    window._time_step_selector._combo.setCurrentIndex(1)
    window._variable_selector._combo.setCurrentIndex(1)
    second = window._current_variable.name
    # A variable first shown at time step 1 takes its range from time step 1.
    assert ranges[-1] == _slice_range(window, second, 1)

    window._time_step_selector._combo.setCurrentIndex(3)
    window._variable_selector._combo.setCurrentIndex(0)
    assert window._current_variable.name == first
    assert ranges[-1] == first_range


def test_recalculate_range_uses_the_displayed_time_step(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path
):
    window, ranges = _open_recording(qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path)
    window._time_step_selector._combo.setCurrentIndex(2)
    _zoom_to_middle_half(qtbot, window)
    zoomed = window._plot_view.current_extent

    qtbot.mouseClick(window._recalculate_range_button, Qt.MouseButton.LeftButton)

    expected = _slice_range(window, "temperature", 2)
    assert ranges[-1] == expected
    assert window._plot_view.current_extent == zoomed  # recalculating keeps the view

    _zoom_to_middle_half(qtbot, window)
    assert ranges[-1] == expected  # the new range sticks


def test_recalculate_range_button_is_keyboard_reachable_and_needs_a_dataset(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path
):
    ranges = _record_colorbar_ranges(monkeypatch)
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    button = window._recalculate_range_button
    assert button.focusPolicy() & Qt.FocusPolicy.TabFocus
    assert not button.isEnabled()

    window.open_paths([grid_path, multi_var_multi_time_data_path])
    assert button.isEnabled()

    window._time_step_selector._combo.setCurrentIndex(3)
    button.setFocus()
    qtbot.keyClick(button, Qt.Key.Key_Space)
    assert ranges[-1] == _slice_range(window, "temperature", 3)


def test_opening_a_dataset_resets_the_ranges(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path
):
    window, ranges = _open_recording(qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path)
    window._time_step_selector._combo.setCurrentIndex(2)
    qtbot.mouseClick(window._recalculate_range_button, Qt.MouseButton.LeftButton)
    assert ranges[-1] == _slice_range(window, "temperature", 2)

    window.open_paths([grid_path, multi_var_multi_time_data_path])

    assert ranges[-1] == _slice_range(window, "temperature", 0)


def test_selecting_a_projection_reprojects_and_resets_the_view(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    # Zoom in first, so we can confirm the projection change resets the view
    # rather than trying to preserve a now-meaningless extent.
    full_x_range, full_y_range = window._plot_view.current_extent
    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=2000):
        window._plot_view.viewport_changed.emit((0.5, 9.5), (0.5, 9.5), 200, 150)
    assert window._plot_view.current_extent != (full_x_range, full_y_range)

    plot_before = window._plot_view._pixmap_item.pixmap().toImage().constBits().tobytes()

    window._projection_selector._combo.setCurrentText("Robinson")

    assert window._current_projection == "Robinson"
    # Robinson coordinates are in projected meters, wildly different in scale
    # from PlateCarree's +/-180 degree extent -- confirms a real reprojection
    # happened, not just a cosmetic redraw.
    new_x_range, new_y_range = window._plot_view.current_extent
    assert abs(new_x_range[1] - new_x_range[0]) > 1000
    plot_after = window._plot_view._pixmap_item.pixmap().toImage().constBits().tobytes()
    assert plot_after != plot_before


def test_projection_selection_persists_across_opening_a_new_dataset(
    qtbot, grid_path, multi_var_multi_time_data_path, single_var_single_time_combined_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    window._projection_selector._combo.setCurrentText("Mollweide")
    assert window._current_projection == "Mollweide"

    window.open_paths([single_var_single_time_combined_path])

    assert window._current_projection == "Mollweide"
    assert window._projection_selector.current_projection() == "Mollweide"


def _plot_bytes(window) -> bytes:
    return window._plot_view._pixmap_item.pixmap().toImage().constBits().tobytes()


def test_selecting_points_redraws_as_points_and_updates_status(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])
    polygon_plot = _plot_bytes(window)
    colorbar_updates = []
    original = window._colorbar_view.display_colorbar
    monkeypatch.setattr(
        window._colorbar_view,
        "display_colorbar",
        lambda image: (colorbar_updates.append(image), original(image)),
    )

    window._render_mode_selector._combo.setCurrentText("Points")

    assert window._current_render_mode is RenderMode.POINTS
    assert _plot_bytes(window) != polygon_plot
    assert colorbar_updates
    assert "Render: Points" in window.statusBar().currentMessage()


def test_switching_back_to_polygons_restores_the_polygon_image(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])
    polygon_plot = _plot_bytes(window)

    window._render_mode_selector._combo.setCurrentText("Points")
    window._render_mode_selector._combo.setCurrentText("Polygons")

    assert _plot_bytes(window) == polygon_plot
    assert "Render: Polygons" in window.statusBar().currentMessage()


def test_choosing_points_before_opening_a_dataset_draws_in_points(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()

    window._render_mode_selector._combo.setCurrentText("Points")
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    assert list(window._current_frame.columns[:2]) == ["x", "y"]
    assert "Render: Points" in window.statusBar().currentMessage()


def _open_in_points(qtbot, *paths):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths(list(paths))
    window._render_mode_selector._combo.setCurrentText("Points")
    return window


def _assert_still_points(window):
    assert window._render_mode_selector.current_render_mode() is RenderMode.POINTS
    assert "Render: Points" in window.statusBar().currentMessage()
    assert list(window._current_frame.columns[:2]) == ["x", "y"]


def _zoom_to_middle_half(qtbot, window):
    (x0, x1), (y0, y1) = window._plot_view.current_extent
    zoomed = (
        (x0 + (x1 - x0) * 0.25, x1 - (x1 - x0) * 0.25),
        (y0 + (y1 - y0) * 0.25, y1 - (y1 - y0) * 0.25),
    )
    with qtbot.waitSignal(window._raster_engine.result_ready, timeout=2000):
        window._plot_view.viewport_changed.emit(*zoomed, 200, 150)
    return zoomed


def test_points_mode_persists_across_variable_time_step_and_colormap_changes(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = _open_in_points(qtbot, grid_path, multi_var_multi_time_data_path)

    window._variable_selector._combo.setCurrentIndex(1)
    _assert_still_points(window)
    window._time_step_selector._combo.setCurrentIndex(2)
    _assert_still_points(window)
    window._colormap_selector._combo.setCurrentText("plasma")
    _assert_still_points(window)


def test_points_mode_persists_across_projection_change_and_rebuilds_centers(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = _open_in_points(qtbot, grid_path, multi_var_multi_time_data_path)

    window._projection_selector._combo.setCurrentText("Robinson")

    _assert_still_points(window)
    centers = window._current_cell_centers
    assert centers.projection == "Robinson"
    viewport = window._plot_view.viewport().size()
    expected = fit_aspect_ratio(
        *full_extent(window._dataset, "Robinson", RenderMode.POINTS, centers),
        max(viewport.width(), 1),
        max(viewport.height(), 1),
    )
    assert window._plot_view.current_extent == expected


def test_points_mode_persists_when_opening_another_dataset(
    qtbot, grid_path, multi_var_multi_time_data_path, global_grid_dataset, monkeypatch
):
    import uxview.main_window as main_window_module

    window = _open_in_points(qtbot, grid_path, multi_var_multi_time_data_path)
    monkeypatch.setattr(main_window_module, "open_dataset", lambda paths: global_grid_dataset)

    window.open_paths([grid_path])

    _assert_still_points(window)
    assert len(window._current_cell_centers.keep) == global_grid_dataset.uxds.uxgrid.n_face


def test_switching_render_mode_while_zoomed_keeps_the_extent(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])
    zoomed = _zoom_to_middle_half(qtbot, window)

    window._render_mode_selector._combo.setCurrentText("Points")
    assert window._plot_view.current_extent == zoomed
    window._render_mode_selector._combo.setCurrentText("Polygons")
    assert window._plot_view.current_extent == zoomed


def test_zoom_in_points_mode_submits_point_frame(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = _open_in_points(qtbot, grid_path, multi_var_multi_time_data_path)
    submitted = []
    original_submit = window._raster_engine.submit
    window._raster_engine.submit = lambda request: (
        submitted.append(request),
        original_submit(request),
    )

    _zoom_to_middle_half(qtbot, window)

    (request,) = submitted
    assert request.render_mode is RenderMode.POINTS
    assert list(request.frame.columns) == ["x", "y", window._current_variable.name]


def test_pan_in_points_mode_keeps_points(qtbot, grid_path, multi_var_multi_time_data_path):
    window = _open_in_points(qtbot, grid_path, multi_var_multi_time_data_path)
    submitted = []
    window._raster_engine.submit = submitted.append
    viewport = window._plot_view.viewport()
    start_x_range = window._plot_view.current_extent[0]

    qtbot.mousePress(viewport, Qt.MouseButton.LeftButton, pos=QPoint(100, 75))
    qtbot.mouseMove(viewport, pos=QPoint(130, 75))
    qtbot.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=QPoint(130, 75))

    assert submitted
    request = submitted[-1]
    assert request.render_mode is RenderMode.POINTS
    assert request.x_range != start_x_range


def test_main_window_can_be_built_in_points_mode(qtbot):
    window = MainWindow(render_mode=RenderMode.POINTS)
    qtbot.addWidget(window)

    assert window._current_render_mode is RenderMode.POINTS
    assert window._render_mode_selector.current_render_mode() is RenderMode.POINTS


def test_main_window_starts_in_polygons_by_default(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window._current_render_mode is RenderMode.POLYGONS
    assert window._render_mode_selector.current_render_mode() is RenderMode.POLYGONS


def _count_polygon_work(monkeypatch) -> dict[str, int]:
    """Count polygon geodataframe builds and POLYGONS-mode extent calls made by
    the window. MainWindow calls full_extent(dataset, projection) without a mode
    for polygons, so a missing mode counts as POLYGONS."""
    import uxview.main_window as main_window_module

    counts = {"geodataframe": 0, "polygon_extent": 0}
    real_build = main_window_module.build_geodataframe
    real_extent = main_window_module.full_extent

    def counting_build(*args, **kwargs):
        counts["geodataframe"] += 1
        return real_build(*args, **kwargs)

    def counting_extent(dataset, projection, render_mode=RenderMode.POLYGONS, *args, **kw):
        if render_mode is RenderMode.POLYGONS:
            counts["polygon_extent"] += 1
        return real_extent(dataset, projection, render_mode, *args, **kw)

    monkeypatch.setattr(main_window_module, "build_geodataframe", counting_build)
    monkeypatch.setattr(main_window_module, "full_extent", counting_extent)
    return counts


def test_starting_in_points_draws_points_first_with_no_polygon_work(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path
):
    counts = _count_polygon_work(monkeypatch)
    window = MainWindow(render_mode=RenderMode.POINTS)
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()

    window.open_paths([grid_path, multi_var_multi_time_data_path])

    assert counts == {"geodataframe": 0, "polygon_extent": 0}
    _assert_still_points(window)


def test_started_in_points_can_switch_to_polygons(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    window = MainWindow(render_mode=RenderMode.POINTS)
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()
    window.open_paths([grid_path, multi_var_multi_time_data_path])

    window._render_mode_selector._combo.setCurrentText("Polygons")

    assert "geometry" in window._current_frame.columns
    assert "Render: Polygons" in window.statusBar().currentMessage()


def test_explicit_or_default_polygons_start_draws_polygons(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    for window in (MainWindow(render_mode=RenderMode.POLYGONS), MainWindow()):
        qtbot.addWidget(window)
        window.show()
        window.open_paths([grid_path, multi_var_multi_time_data_path])

        assert window._render_mode_selector.current_render_mode() is RenderMode.POLYGONS
        assert "Render: Polygons" in window.statusBar().currentMessage()
        assert "geometry" in window._current_frame.columns


def test_points_start_with_no_files_draws_the_first_opened_dataset_as_points(
    qtbot, monkeypatch, grid_path, multi_var_multi_time_data_path, invalid_dataset_path
):
    window = MainWindow(render_mode=RenderMode.POINTS)
    qtbot.addWidget(window)
    window.resize(200, 150)
    window.show()

    assert window._render_mode_selector.current_render_mode() is RenderMode.POINTS
    assert window._current_frame is None

    calls: list[tuple[str, str]] = []
    _no_op_critical(monkeypatch, calls)
    window.open_paths([invalid_dataset_path])
    assert len(calls) == 1
    assert window._render_mode_selector.current_render_mode() is RenderMode.POINTS

    window.open_paths([grid_path, multi_var_multi_time_data_path])

    _assert_still_points(window)
