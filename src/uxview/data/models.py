from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Variable:
    """A named, plottable quantity defined on the dataset's grid faces."""

    name: str
    display_name: str
    has_time_dimension: bool
    value_range: tuple[float, float] | None = None


@dataclass(frozen=True)
class TimeStep:
    """A single point along the dataset's time dimension."""

    index: int
    label: str
