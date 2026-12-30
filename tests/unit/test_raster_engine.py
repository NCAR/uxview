from __future__ import annotations

from uxview.render.raster import RasterEngine


def test_stale_generation_result_is_discarded(qtbot):
    engine = RasterEngine()
    received = []
    engine.result_ready.connect(received.append)

    engine._generation = 5
    engine._on_job_finished("stale-result", generation=3)

    assert received == []


def test_current_generation_result_is_emitted(qtbot):
    engine = RasterEngine()
    received = []
    engine.result_ready.connect(received.append)

    engine._generation = 5
    engine._on_job_finished("fresh-result", generation=5)

    assert received == ["fresh-result"]


def test_submit_runs_aggregation_on_background_thread_and_emits_result(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    from uxview.data.dataset import open_dataset
    from uxview.render.models import ZoomRasterRequest
    from uxview.render.raster import build_geodataframe, full_extent

    dataset = open_dataset([grid_path, multi_var_multi_time_data_path])
    variable = dataset.variables[0]
    x_range, y_range = full_extent(dataset, "PlateCarree")
    # Building the geodataframe is main-thread-only (touches cartopy/PROJ) --
    # done here, matching how main_window.py caches it before any pan/zoom.
    geodataframe = build_geodataframe(dataset, variable, dataset.time_steps[0], "PlateCarree")

    engine = RasterEngine()
    request = ZoomRasterRequest(
        geodataframe=geodataframe,
        variable_name=variable.name,
        colormap="viridis",
        x_range=x_range,
        y_range=y_range,
        plot_width=16,
        plot_height=16,
    )

    with qtbot.waitSignal(engine.result_ready, timeout=2000) as blocker:
        engine.submit(request)

    (result,) = blocker.args
    assert result.image.width() == 16
    assert result.image.height() == 16


def test_submit_discards_superseded_in_flight_request(
    qtbot, grid_path, multi_var_multi_time_data_path
):
    from uxview.data.dataset import open_dataset
    from uxview.render.models import ZoomRasterRequest
    from uxview.render.raster import build_geodataframe, full_extent

    dataset = open_dataset([grid_path, multi_var_multi_time_data_path])
    variable = dataset.variables[0]
    x_range, y_range = full_extent(dataset, "PlateCarree")
    geodataframe = build_geodataframe(dataset, variable, dataset.time_steps[0], "PlateCarree")

    engine = RasterEngine()
    results = []
    engine.result_ready.connect(results.append)

    def make_request(width: int):
        return ZoomRasterRequest(
            geodataframe=geodataframe,
            variable_name=variable.name,
            colormap="viridis",
            x_range=x_range,
            y_range=y_range,
            plot_width=width,
            plot_height=16,
        )

    engine.submit(make_request(16))
    engine.submit(make_request(32))

    qtbot.waitUntil(lambda: len(results) >= 1, timeout=2000)
    # Give any (incorrectly) superseded first job a chance to also arrive.
    qtbot.wait(200)

    assert len(results) == 1
    assert results[0].image.width() == 32
