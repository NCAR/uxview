"""The command line rejects a bad --render value quickly and without opening a
window (FR-008, SC-004)."""

from __future__ import annotations

import os
import subprocess
import sys
import time

_ENV = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}


def test_bad_render_value_fails_fast_with_accepted_values():
    """Wall-clock time can vary on a slow or loaded machine: if only the timing
    assertion fails, re-run before treating it as a regression. The reliable
    guard against slow startup imports is
    test_parsing_does_not_load_the_application below."""
    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, "-m", "uxview", "--render", "pointz"],
        capture_output=True,
        text=True,
        timeout=30,
        env=_ENV,
    )
    elapsed = time.perf_counter() - start

    assert result.returncode == 2
    assert "invalid choice" in result.stderr
    assert "points" in result.stderr and "polygons" in result.stderr
    assert elapsed < 1.0, f"took {elapsed:.2f} s"


def test_parsing_does_not_load_the_application():
    """Qt, uxarray and datashader load only after the command line is parsed,
    so argument errors are reported without that cost (research.md section 3)."""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, uxview.__main__; print('uxview.app' in sys.modules)",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        env=_ENV,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"
