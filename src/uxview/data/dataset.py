from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import uxarray as ux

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
    if len(resolved) == 1:
        data_source: Path | list[Path] = resolved[0]
    elif len(resolved) == 2:
        data_source = resolved[1]
    else:
        data_source = resolved[1:]

    try:
        uxds = ux.open_dataset(grid_source, data_source)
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


def _detect_time_dim(uxds: ux.UxDataset) -> str | None:
    """The dataset's time/record dimension name, whatever the source file calls
    it (e.g. "time" per UGRID/CF, "Time" for MPAS) -- found by looking at what
    non-grid, non-face dimension face-centered variables actually carry, rather
    than assuming a fixed name.
    """
    grid_dims = set(uxds.uxgrid.dims)
    candidates: set[str] = set()
    for da in uxds.data_vars.values():
        dims = set(da.dims)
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
