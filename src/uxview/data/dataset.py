from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import uxarray as ux
import xarray as xr

from uxview.data.models import TimeStep, Variable

_FACE_DIM = "n_face"


class DatasetLoadError(Exception):
    """Raised when file(s) cannot be opened as a supported unstructured-grid dataset.

    Wraps whatever underlying UXarray/xarray/netCDF exception occurred, so callers
    (the UI layer) only need to catch this one type (contracts/dataset-loader.md).
    """


@dataclass(frozen=True)
class Dataset:
    """An opened unstructured-grid data source (spec.md Key Entities: Dataset)."""

    source_paths: list[Path]
    label: str
    uxds: ux.UxDataset
    variables: list[Variable]
    time_steps: list[TimeStep]
    time_dim: str | None
    """The dataset's time/record dimension name (e.g. "time" per UGRID/CF, "Time"
    for MPAS) -- UXarray normalizes grid dims (n_face, n_node, ...) but leaves this
    one exactly as the source file names it, so it must be tracked per dataset
    rather than assumed. `None` if the dataset has no time dimension at all."""


def open_dataset(paths: Sequence[Path | str]) -> Dataset:
    """Open an unstructured-grid dataset from one or more files.

    Auto-detects (research.md §3) between a single combined grid+data file (one
    path, used as both the grid source and the data source) and a grid file plus
    one or more separate data files (first path is the grid, the rest are data).
    """
    resolved = [Path(p) for p in paths]
    if not resolved:
        raise DatasetLoadError("No file was selected.")

    grid_source = resolved[0]
    data_sources = resolved[1:] or [resolved[0]]

    try:
        uxds = _open_uxdataset(grid_source, data_sources)
    except Exception as exc:
        joined = ", ".join(str(p) for p in resolved)
        raise DatasetLoadError(
            f"Could not open {joined} as an unstructured-grid dataset: {exc}"
        ) from exc

    time_dim = _detect_time_dim(uxds)
    variables = _discover_variables(uxds, time_dim)
    if not variables:
        joined = ", ".join(str(p) for p in resolved)
        raise DatasetLoadError(f"{joined} does not contain any face-centered plottable variables.")

    time_steps = _discover_time_steps(uxds, time_dim)
    label = resolved[0].name if len(resolved) == 1 else " + ".join(p.name for p in resolved)

    return Dataset(
        source_paths=resolved,
        label=label,
        uxds=uxds,
        variables=variables,
        time_steps=time_steps,
        time_dim=time_dim,
    )


# uxarray annotates `open_mfdataset(paths: str | PathLike, **kwargs: dict[...])`,
# but its own docstring passes a list of paths and it forwards kwargs such as
# `combine=` to xarray. Typed as Any so mypy checks our call against what the
# function accepts rather than its too-narrow annotations.
_open_mfdataset: Any = ux.open_mfdataset


def _open_uxdataset(grid_source: Path, data_sources: list[Path]) -> ux.UxDataset:
    """Open a grid with one data file, or with several data files combined.

    Several data files are first combined by their coordinates, which orders
    time-split files by their time values and merges files holding different
    variables. Files whose record dimension has no coordinate values (e.g. MPAS
    "Time") cannot be ordered that way, so they are joined in the order given
    along the files' unlimited (record) dimension instead.
    """
    if len(data_sources) == 1:
        return ux.open_dataset(grid_source, data_sources[0])
    try:
        return _open_mfdataset(grid_source, data_sources)
    except ValueError:
        record_dim = _unlimited_dim(data_sources[0])
        if record_dim is None:
            raise
        return _open_mfdataset(
            grid_source, data_sources, combine="nested", concat_dim=record_dim
        )


def _unlimited_dim(path: Path) -> str | None:
    """The file's single unlimited (record) dimension, if it has exactly one."""
    with xr.open_dataset(path) as ds:
        unlimited = list(ds.encoding.get("unlimited_dims", ()))
    return str(unlimited[0]) if len(unlimited) == 1 else None


def slice_value_range(
    dataset: Dataset, variable: Variable, time_step: TimeStep
) -> tuple[float, float]:
    """The min and max of one variable over every cell at one time step,
    ignoring missing values; (nan, nan) if every value is missing.

    This is the fixed color-scale range: it does not depend on the view, so
    pan and zoom never change it.
    """
    da = dataset.uxds[variable.name]
    if variable.has_time_dimension:
        da = da.isel({dataset.time_dim: time_step.index})
    values = np.asarray(da.values, dtype=float)
    if values.size == 0 or np.all(np.isnan(values)):
        return (float("nan"), float("nan"))
    return (float(np.nanmin(values)), float(np.nanmax(values)))


def _detect_time_dim(uxds: ux.UxDataset) -> str | None:
    """The dataset's time/record dimension name, whatever the source file calls
    it (e.g. "time" per UGRID/CF, "Time" for MPAS) -- found by looking at what
    non-grid, non-face dimension face-centered variables actually carry, rather
    than assuming a fixed name.
    """
    grid_dims = {str(d) for d in uxds.uxgrid.dims}
    candidates: set[str] = set()
    for da in uxds.data_vars.values():
        dims = {str(d) for d in da.dims}
        if _FACE_DIM not in dims:
            continue
        extra = dims - grid_dims - {_FACE_DIM}
        if len(extra) == 1:
            candidates |= extra
    if len(candidates) == 1:
        return next(iter(candidates))
    return None


def _discover_variables(uxds: ux.UxDataset, time_dim: str | None) -> list[Variable]:
    variables: list[Variable] = []
    for name, da in uxds.data_vars.items():
        dims = set(da.dims)
        # Face-centered, spatial variables only: no dims besides n_face and
        # (optionally) the dataset's one time/record dimension. This excludes
        # node/edge data, grid topology/connectivity arrays (which also carry the
        # n_face dim, e.g. face_node_connectivity), non-spatial scalar variables
        # (Edge Case in spec.md), and higher-dimensional fields (e.g. a vertical
        # level axis) that this feature does not yet support plotting.
        if _FACE_DIM not in dims:
            continue
        non_face_dims = dims - {_FACE_DIM}
        allowed_extra = {time_dim} if time_dim else set()
        if non_face_dims - allowed_extra:
            continue
        variables.append(
            Variable(
                name=str(name),
                display_name=str(name),
                has_time_dimension=bool(time_dim) and time_dim in dims,
            )
        )
    return variables


def _discover_time_steps(uxds: ux.UxDataset, time_dim: str | None) -> list[TimeStep]:
    if not time_dim:
        return [TimeStep(index=0, label="(single time step)")]
    size = int(uxds.sizes[time_dim])
    if size <= 1:
        return [TimeStep(index=0, label="(single time step)")]
    if time_dim in uxds.coords:
        values = uxds[time_dim].values
        return [TimeStep(index=i, label=str(value)) for i, value in enumerate(values)]
    return [TimeStep(index=i, label=f"Time step {i}") for i in range(size)]
