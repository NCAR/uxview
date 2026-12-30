# Contract: Dataset Loader (`data/dataset.py`)

This is an internal module contract (no network/REST surface — this is a desktop app),
documented so it can be tested and benchmarked in isolation per the constitution's
Code Quality and Performance Requirements principles.

## `open_dataset(paths: list[Path]) -> Dataset`

**Input**:
- `paths`: either a single path (combined grid+data file) or a grid path followed by
  one or more data paths (research.md §3). Caller (the "open" UI action) is responsible
  for presenting this choice to the researcher; this function only implements the
  auto-detection/dispatch logic described in research.md §3.

**Output**: a fully populated `Dataset` (data-model.md) with `variables` and
`time_steps` already discovered — the caller does not need a separate "list variables"
round trip.

**Errors**:
- Raises a single well-defined exception type (e.g. `DatasetLoadError`) for any failure
  to parse the file(s) as a supported unstructured-grid convention, wrapping whatever
  underlying UXarray/xarray exception occurred. Callers (the UI layer) MUST catch this
  and present FR-008's "clear error message" — they MUST NOT need to catch raw
  UXarray/xarray/netCDF exception types.
- MUST NOT raise for a dataset that opens successfully but has exactly one time step or
  exactly one plottable variable — those are valid, not error states (data-model.md
  Dataset validation rules).

**Performance contract**: for a "typical" dataset (per SC-001, opens-to-plot within
10s including the first rasterization), `open_dataset()` itself is expected to be a
small fraction of that budget — it only opens metadata/coordinates, not materializing
a raster. This is the boundary the Phase 1 benchmark (constitution Performance
Requirements) measures against.

## `Dataset.variables` / `Dataset.time_steps`

Pure data access, already populated by `open_dataset()` — no I/O on access.
