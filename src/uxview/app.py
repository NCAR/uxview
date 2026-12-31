from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication

from uxview.main_window import MainWindow
from uxview.render.models import DEFAULT_RENDER_MODE, RenderMode


def run(
    argv: list[str] | None = None,
    files: list[Path] | None = None,
    render_mode: RenderMode = DEFAULT_RENDER_MODE,
) -> int:
    """Boot the QApplication and main window; returns the process exit code.

    `files` (research.md §3): one path opens a combined grid+data file; a grid
    path followed by one or more data paths opens them as separate files -- the
    same auto-detection `open_dataset()` uses for the "Open" menu actions.
    `render_mode` is the mode the window starts in, so the first plot is drawn in
    it without first drawing in the other mode.
    """
    app = QApplication(argv if argv is not None else sys.argv)
    window = MainWindow(render_mode=render_mode)
    # Show first: the plot view's viewport has no real size until the window is
    # actually shown and laid out (it reports a tiny pre-layout placeholder size
    # before that), so opening files first would rasterize at the wrong
    # resolution with nothing to trigger a re-render afterwards.
    window.show()
    if files:
        window.open_paths(files)
    # Block quitting until any in-flight background rasterize() job (User Story 3's
    # RasterEngine) finishes, so it never emits on a QObject that quit has already
    # started tearing down.
    app.aboutToQuit.connect(QThreadPool.globalInstance().waitForDone)
    return app.exec()
