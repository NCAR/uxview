# Quickstart: UXarray Unstructured Grid Viewer

Validation guide for the three user stories in [spec.md](./spec.md). See
[data-model.md](./data-model.md) and [contracts/](./contracts/) for the interfaces
these steps exercise.

## Prerequisites

- Python 3.11+
- A sample unstructured-grid dataset (e.g., one of UXarray's own test/example datasets,
  or an MPAS/UGRID-convention NetCDF file) — either a single combined file, or a grid
  file plus a separate data file

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"   # installs uxarray, datashader, spatialpandas, PySide6, pytest, pytest-qt
```

## Run the app

```bash
python -m uxview
```

## Validate User Story 1 — open a dataset and view its default plot

1. Use the app's "Open" action and select a sample dataset (single file, or grid file
   + data file(s) per research.md §3).
2. **Expected**: within a few seconds, a rasterized plot of a default variable at a
   default time step appears (FR-002, SC-001).
3. Open a second, different valid dataset.
4. **Expected**: the plot is replaced with the new dataset's default plot (no leftover
   state from the first).
5. Attempt to open a file that is not a valid unstructured-grid dataset.
6. **Expected**: a clear error message appears; the previously displayed plot is
   unchanged (FR-008).

## Validate User Story 2 — select variable and time step

1. With a multi-variable, multi-time-step dataset loaded, choose a different variable
   from the variable widget.
2. **Expected**: the plot updates to the new variable at the currently selected time
   step, within a few seconds (SC-002).
3. Choose a different time step from the time-step widget.
4. **Expected**: the plot updates to the currently selected variable at the new time
   step.
5. Open a dataset with only one time step.
6. **Expected**: the time-step widget clearly shows there is only one option, rather
   than appearing empty or broken.

## Validate User Story 3 — zoom with the mouse

1. With a plot displayed, scroll to zoom in on a region of interest.
2. **Expected**: the plot redraws showing that region with more spatial detail
   (re-aggregated, not just a stretched image — research.md §4).
3. Scroll the other direction to zoom back out.
4. **Expected**: the view returns toward the full data extent.
5. While zoomed in, change the selected variable or time step.
6. **Expected**: the plot updates in place; the zoomed extent is preserved rather than
   resetting (FR-007).

## Automated checks

```bash
pytest tests/unit tests/contract      # rasterization pipeline + dataset loader, no display needed
pytest tests/integration              # pytest-qt widget-level tests
```
