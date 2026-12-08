import shutil
from pathlib import Path

import pandas as pd
import pytest
import requests

from energy_pipeline import pipeline

FROZEN = Path(__file__).resolve().parents[1] / "data" / "frozen"


@pytest.fixture
def no_internet(monkeypatch):
    def refuse(*args, **kwargs):
        raise requests.ConnectionError("no internet in this test")

    monkeypatch.setattr(requests, "get", refuse)


def data_dir_with_frozen_copy(folder: Path) -> Path:
    shutil.copytree(FROZEN, folder / "frozen")
    return folder


def test_pipeline_frozen_runs_offline(tmp_path, no_internet):
    output = pipeline.run("frozen", data_dir_with_frozen_copy(tmp_path))
    table = pd.read_parquet(output)
    assert len(table) > 10_000
    assert table["consumption_mw"].notna().all()


def test_pipeline_is_idempotent(tmp_path, no_internet):
    data_dir = data_dir_with_frozen_copy(tmp_path)
    first = pd.read_parquet(pipeline.run("frozen", data_dir))
    second = pd.read_parquet(pipeline.run("frozen", data_dir))
    assert len(second) == len(first)
    assert second["timestamp"].is_unique


def test_pipeline_works_in_path_with_spaces_and_accents(tmp_path, no_internet):
    folder = tmp_path / "Mes données 2026"
    folder.mkdir()
    output = pipeline.run("frozen", data_dir_with_frozen_copy(folder))
    table = pd.read_parquet(output)
    assert len(table) > 10_000
    assert table["consumption_mw"].notna().all()


def test_merge_keeps_the_new_row_for_the_same_hour(tmp_path):
    hour = pd.Timestamp("2026-01-01 00:00", tz="UTC")
    output = tmp_path / "table.parquet"
    pd.DataFrame({"timestamp": [hour], "consumption_mw": [4000.0]}).to_parquet(output)
    new = pd.DataFrame({"timestamp": [hour], "consumption_mw": [4100.0]})
    merged = pipeline.merge_with_existing(new, output)
    assert merged["consumption_mw"].tolist() == [4100.0]


def test_invalid_frozen_data_exits_with_code_1_and_saves_nothing(
    tmp_path, monkeypatch, no_internet
):
    data_dir = data_dir_with_frozen_copy(tmp_path)
    consumption_file = data_dir / "frozen" / "consumption_paca.csv"
    raw = pd.read_csv(consumption_file, sep=";")
    raw.loc[0, "consommation"] = -40
    raw.to_csv(consumption_file, sep=";", index=False)

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setattr("sys.argv", ["pipeline", "--source", "frozen"])
    with pytest.raises(SystemExit) as exit_info:
        pipeline.main()
    assert exit_info.value.code == 1
    assert not (data_dir / "processed" / pipeline.OUTPUT_NAME).exists()
