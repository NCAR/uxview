from __future__ import annotations

from uxview.data.dataset import open_dataset


def test_open_grid_plus_data_files_discovers_variables_and_time_steps(
    grid_path, multi_var_multi_time_data_path
):
    dataset = open_dataset([grid_path, multi_var_multi_time_data_path])

    names = {v.name for v in dataset.variables}
    assert names == {"temperature", "pressure"}
    assert all(v.has_time_dimension for v in dataset.variables)
    assert len(dataset.time_steps) == 4
    assert dataset.time_steps[0].index == 0


def test_open_dataset_excludes_non_spatial_scalar_variable(
    grid_path, multi_var_multi_time_data_path
):
    dataset = open_dataset([grid_path, multi_var_multi_time_data_path])

    assert "model_version" not in {v.name for v in dataset.variables}


def test_open_single_combined_file_auto_detects_grid_and_data(
    single_var_single_time_combined_path,
):
    dataset = open_dataset([single_var_single_time_combined_path])

    assert [v.name for v in dataset.variables] == ["temperature"]
    assert dataset.variables[0].has_time_dimension is False


def test_open_dataset_with_single_time_step_reports_exactly_one(
    single_var_single_time_combined_path,
):
    dataset = open_dataset([single_var_single_time_combined_path])

    assert len(dataset.time_steps) == 1


def test_open_dataset_label_reflects_source(grid_path, multi_var_multi_time_data_path):
    dataset = open_dataset([grid_path, multi_var_multi_time_data_path])

    assert grid_path.name in dataset.label
    assert multi_var_multi_time_data_path.name in dataset.label


def test_open_dataset_detects_time_dimension_regardless_of_its_name(
    grid_path, mpas_style_data_path
):
    """Regression test: MPAS files name their record dimension "Time" (capital
    T), unlike the "time" convention used elsewhere -- this must not cause every
    variable to be silently excluded as non-spatial."""
    dataset = open_dataset([grid_path, mpas_style_data_path])

    assert dataset.time_dim == "Time"
    assert [v.name for v in dataset.variables] == ["t2m"]
    assert dataset.variables[0].has_time_dimension is True
    assert len(dataset.time_steps) == 4


def test_open_dataset_time_steps_get_generic_labels_when_no_coordinate_exists(
    grid_path, mpas_style_data_path
):
    dataset = open_dataset([grid_path, mpas_style_data_path])

    assert [t.label for t in dataset.time_steps] == [
        "Time step 0",
        "Time step 1",
        "Time step 2",
        "Time step 3",
    ]
