from __future__ import annotations

import pytest

from uxview.data.dataset import DatasetLoadError, open_dataset


def test_invalid_file_raises_dataset_load_error(invalid_dataset_path):
    with pytest.raises(DatasetLoadError):
        open_dataset([invalid_dataset_path])


def test_valid_single_time_step_dataset_does_not_raise(single_var_single_time_combined_path):
    dataset = open_dataset([single_var_single_time_combined_path])

    assert len(dataset.time_steps) == 1


def test_valid_single_variable_dataset_does_not_raise(single_var_single_time_combined_path):
    dataset = open_dataset([single_var_single_time_combined_path])

    assert len(dataset.variables) == 1


def test_no_paths_raises_dataset_load_error():
    with pytest.raises(DatasetLoadError):
        open_dataset([])
