from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from energy_pipeline.config import PROJECT_ROOT, load_config


@pytest.fixture
def config_path(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        '[paths]\ndata_dir = "data"\n'
        '[consumption]\nregion_code = "93"\n'
        "[weather]\nlatitude = 43.2965\nlongitude = 5.3698\n",
        encoding="utf-8",
    )
    return path


def test_default_config_is_independent_of_working_directory(tmp_path, monkeypatch):
    monkeypatch.delenv("DATA_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    config = load_config()
    assert config.data_dir == PROJECT_ROOT / "data"
    assert config.region_code == "93"
    assert config.latitude == 43.2965
    assert config.longitude == 5.3698


def test_relative_data_path_is_resolved_from_config_location(config_path, monkeypatch):
    monkeypatch.delenv("DATA_DIR", raising=False)
    assert load_config(config_path).data_dir == config_path.parent / "data"


def test_absolute_environment_override_wins(config_path, tmp_path, monkeypatch):
    override = tmp_path / "other-data"
    monkeypatch.setenv("DATA_DIR", str(override))
    assert load_config(config_path).data_dir == override


def test_relative_environment_override_uses_config_location(config_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", "other-data")
    assert load_config(config_path).data_dir == config_path.parent / "other-data"


def test_empty_environment_override_falls_back_to_file(config_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", "")
    assert load_config(config_path).data_dir == config_path.parent / "data"


def test_absolute_data_path_from_file_is_preserved(config_path, tmp_path, monkeypatch):
    monkeypatch.delenv("DATA_DIR", raising=False)
    absolute = tmp_path / "absolute-data"
    content = config_path.read_text().replace(
        'data_dir = "data"', f'data_dir = "{absolute.as_posix()}"'
    )
    config_path.write_text(content)
    assert load_config(config_path).data_dir == absolute


def test_relative_config_path_is_supported(config_path, monkeypatch):
    monkeypatch.delenv("DATA_DIR", raising=False)
    monkeypatch.chdir(config_path.parent)
    assert load_config(Path("config.toml")).data_dir == config_path.parent / "data"


def test_config_is_immutable(config_path, monkeypatch):
    monkeypatch.delenv("DATA_DIR", raising=False)
    config = load_config(config_path)
    with pytest.raises(FrozenInstanceError):
        config.region_code = "00"
