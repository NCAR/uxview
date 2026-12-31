# Quickstart: Choose the Render Mode at Startup

How to check the feature end to end. For the exact behavior expected, see
[contracts/cli.md](./contracts/cli.md).

## Prerequisites

- Development install: `pip install -e ".[dev]"` (Python 3.12+).
- A coarse dataset, e.g. any small UGRID grid + data pair.
- For the speed check, a dataset of at least 1M cells, either a real one or the
  synthetic grid in `tests/data/grids.py` (`make_global_dataset(0.25)`, 1,036,800 cells).

## Automated checks

```bash
pytest tests/                    # full suite, including the new CLI and startup tests
pytest -m slow tests/            # benchmarks, including time to first plot per mode
ruff check . && mypy src
```

## Manual pass (constitution: UX Consistency gate)

1. **Help**: `uxview --help` lists `--render {points,polygons}`, says when each mode
   suits, and gives the default (polygons).
2. **Large data in Points**: `uxview --render points <large grid> <data>`. The first
   plot appears as points, with no polygon plot first. The Render selector shows
   **Points** and the status bar shows `Render: Points`. Switch to Polygons: it
   redraws as polygons.
3. **Coarse data in Polygons**: `uxview --render polygons <coarse grid> <data>`. Cells
   are filled, and the selector shows **Polygons**.
4. **Default unchanged**: `uxview <coarse grid> <data>` starts in Polygons, as before.
5. **No files**: `uxview --render points`. The empty window's selector shows **Points**.
   Open a dataset with **File → Open…**: it draws as points.
6. **Option position and case**: `uxview <grid> --render POINTS <data>` starts in Points.
7. **Mistakes**: `uxview --render pointz` and `uxview --render` each print an error
   naming the problem and the accepted values, within about a second. Neither opens a
   window, and `echo $?` prints `2`.

## Speed check (SC-001)

Time from launch to the first plot on the ≥1M-cell dataset, with `--render points`
and with `--render polygons`. Points should be at least 2× faster. The research
prototype measured 0.60 s against 3.80 s (research.md §1).
