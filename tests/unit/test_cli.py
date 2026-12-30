from __future__ import annotations

from pathlib import Path

from uxview.__main__ import parse_args


def test_parse_args_with_no_files():
    args = parse_args([])
    assert args.files == []


def test_parse_args_with_single_combined_file():
    args = parse_args(["combined.nc"])
    assert args.files == [Path("combined.nc")]


def test_parse_args_with_grid_and_data_files():
    args = parse_args(["grid.nc", "data1.nc", "data2.nc"])
    assert args.files == [Path("grid.nc"), Path("data1.nc"), Path("data2.nc")]
