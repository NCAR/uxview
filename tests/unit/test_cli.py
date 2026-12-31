from __future__ import annotations

import sys
from pathlib import Path

import pytest

import uxview.__main__ as cli
from uxview.__main__ import parse_args
from uxview.render.models import RenderMode


def test_parse_args_with_no_files():
    args = parse_args([])
    assert args.files == []


def test_parse_args_with_single_combined_file():
    args = parse_args(["combined.nc"])
    assert args.files == [Path("combined.nc")]


def test_parse_args_with_grid_and_data_files():
    args = parse_args(["grid.nc", "data1.nc", "data2.nc"])
    assert args.files == [Path("grid.nc"), Path("data1.nc"), Path("data2.nc")]


def test_render_points_selects_points_mode():
    assert parse_args(["--render", "points", "a.nc"]).render is RenderMode.POINTS


@pytest.mark.parametrize("value", ["Points", "POINTS", "pOiNtS"])
def test_render_value_is_case_insensitive(value):
    assert parse_args(["--render", value]).render is RenderMode.POINTS


def test_render_option_may_sit_between_file_names():
    args = parse_args(["grid.nc", "--render", "points", "data.nc"])
    assert args.files == [Path("grid.nc"), Path("data.nc")]
    assert args.render is RenderMode.POINTS


def test_repeated_render_option_last_one_wins():
    assert parse_args(["--render", "points", "--render", "polygons"]).render is (
        RenderMode.POLYGONS
    )


def test_main_passes_files_and_render_mode_to_run(monkeypatch):
    import uxview.app

    calls = []

    def fake_run(argv=None, files=None, render_mode=None):
        calls.append((files, render_mode))
        return 0

    monkeypatch.setattr(uxview.app, "run", fake_run)
    monkeypatch.setattr(cli, "run", fake_run, raising=False)
    monkeypatch.setattr(sys, "argv", ["uxview", "--render", "points", "grid.nc", "data.nc"])

    with pytest.raises(SystemExit) as exit_info:
        cli.main()

    assert exit_info.value.code == 0
    assert calls == [([Path("grid.nc"), Path("data.nc")], RenderMode.POINTS)]


def test_render_polygons_selects_polygons_mode():
    assert parse_args(["--render", "polygons", "a.nc"]).render is RenderMode.POLYGONS


def test_render_defaults_to_polygons():
    assert parse_args(["a.nc"]).render is RenderMode.POLYGONS
    assert parse_args([]).render is RenderMode.POLYGONS


def test_unknown_render_value_exits_2_listing_accepted_values(capsys):
    with pytest.raises(SystemExit) as exit_info:
        parse_args(["--render", "pointz"])

    assert exit_info.value.code == 2
    err = capsys.readouterr().err
    assert "pointz" in err
    assert "points" in err and "polygons" in err


def test_missing_render_value_exits_2(capsys):
    with pytest.raises(SystemExit) as exit_info:
        parse_args(["--render"])

    assert exit_info.value.code == 2
    assert "expected one argument" in capsys.readouterr().err


def test_help_describes_render_option_values_and_default(capsys):
    with pytest.raises(SystemExit) as exit_info:
        parse_args(["--help"])

    assert exit_info.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "--render {points,polygons}" in out
    assert "coarse grids" in out and "very large grids" in out
    assert "Default: polygons" in out
