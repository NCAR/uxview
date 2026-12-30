# Quickstart: Validating Point Rendering Mode

**Feature**: [spec.md](./spec.md) | **Contracts**: [contracts/](./contracts/)

## Prerequisites

The same environment as 001 (`pip install -e ".[dev]"`). No new dependencies are needed:
pandas, datashader and cartopy are already installed.

## Automated checks

```bash
ruff check src tests && mypy src            # Code Quality gate
pytest tests/unit tests/contract            # point frame, cell-set equality, aggregation, no display needed
pytest tests/integration                    # pytest-qt: selector, mode persistence, extent preservation
pytest -m slow tests/unit/test_raster_benchmark.py -s   # ~1M-cell timings for the PR description (excluded from the default run)
```

What each suite proves:

| Check | Proves | Spec |
|---|---|---|
| Cell-set equality for each of the 7 projections | Point mode draws exactly the cells that polygon mode draws | FR-003, Q2 |
| Polygon golden image (from the pre-feature commit) matches byte for byte | Polygon mode is unchanged | FR-002, SC-004 |
| Point-mode aggregate: each isolated center fills exactly one pixel | One-pixel points | FR-003, Q1 |
| Mode persists across variable, time step, colormap, projection, zoom, pan and dataset open | The chosen mode sticks | FR-005, SC-005 |
| Switching mode keeps `PlotView.current_extent` | Zoom is preserved | FR-006 |
| Status bar text includes `Render: Points` | Mode is shown | FR-009 |
| Benchmark on a grid of about 1 million cells | Speed targets are met | SC-001–SC-003 |

## Manual pass (constitution: UX Consistency gate)

Run the following in the running desktop app (`uxview <file.nc>`), using a global dataset
with at least 1 million cells (for example an MPAS 30-km mesh):

1. **Golden path**: Open the dataset, which draws in Polygons. Choose **Points** under
   "Render". The plot redraws as colored points within 2 seconds, and the legend range is
   plausible. The status bar shows `Render: Points`.
2. **Mode persists**: In Points, change the variable, then the time step, then the colormap,
   then the projection (try Orthographic). Each redraw stays in Points.
3. **Zoom is preserved**: Zoom into a small region. Switch to Polygons and back to Points.
   The view stays on the same region.
4. **Edge case, coarse grid zoomed in**: On a coarse grid, zoom in until the cells are much
   larger than a pixel. You see isolated one-pixel points with background between them, and
   nothing is filled in.
5. **Edge case, no dataset open**: Start the app, choose Points, then open a dataset. It draws
   straight away in Points.
6. **Keyboard**: Tab to the Render selector and change it with the arrow keys.
