from __future__ import annotations

from pathlib import Path

import uxview.app as app_module
from uxview.render.models import RenderMode


def test_run_shows_window_before_opening_startup_files(monkeypatch):
    """The plot view's viewport has no real size until the window is shown and
    laid out (regression: opening files first rasterized at a stale, tiny
    pre-layout size that was never corrected afterwards)."""
    calls: list[str] = []
    opened_with: list[list[Path]] = []

    class FakeWindow:
        def open_paths(self, paths):
            opened_with.append(paths)
            calls.append("open_paths")

        def show(self):
            calls.append("show")

    class FakeApp:
        def __init__(self, argv):
            pass

        def exec(self):
            return 0

        @property
        def aboutToQuit(self):
            class _Signal:
                def connect(self, slot):
                    pass

            return _Signal()

    monkeypatch.setattr(app_module, "MainWindow", lambda render_mode: FakeWindow())
    monkeypatch.setattr(app_module, "QApplication", FakeApp)

    files = [Path("grid.nc"), Path("data.nc")]
    exit_code = app_module.run(files=files)

    assert exit_code == 0
    assert opened_with == [files]
    assert calls == ["show", "open_paths"]


def test_run_does_not_open_anything_when_no_files_given(monkeypatch):
    opened_with: list[list[Path]] = []

    class FakeWindow:
        def open_paths(self, paths):
            opened_with.append(paths)

        def show(self):
            pass

    class FakeApp:
        def __init__(self, argv):
            pass

        def exec(self):
            return 0

        @property
        def aboutToQuit(self):
            class _Signal:
                def connect(self, slot):
                    pass

            return _Signal()

    monkeypatch.setattr(app_module, "MainWindow", lambda render_mode: FakeWindow())
    monkeypatch.setattr(app_module, "QApplication", FakeApp)

    app_module.run(files=None)

    assert opened_with == []


def test_run_builds_the_window_in_the_requested_render_mode(monkeypatch):
    modes: list[RenderMode] = []

    class FakeWindow:
        def open_paths(self, paths):
            pass

        def show(self):
            pass

    class FakeApp:
        def __init__(self, argv):
            pass

        def exec(self):
            return 0

        @property
        def aboutToQuit(self):
            class _Signal:
                def connect(self, slot):
                    pass

            return _Signal()

    def fake_main_window(render_mode):
        modes.append(render_mode)
        return FakeWindow()

    monkeypatch.setattr(app_module, "MainWindow", fake_main_window)
    monkeypatch.setattr(app_module, "QApplication", FakeApp)

    app_module.run(files=None, render_mode=RenderMode.POINTS)
    app_module.run(files=None)

    assert modes == [RenderMode.POINTS, RenderMode.POLYGONS]
