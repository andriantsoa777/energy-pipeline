import pandas as pd
import pandera.errors
import pytest

from energy_pipeline.validate import validate_hourly


def small_hourly_table() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2026-01-01", periods=3, freq="h", tz="UTC"),
            "consumption_mw": [4200.0, 4100.0, 3900.0],
            "solar_mw": [0.0, 0.0, 12.5],
            "wind_mw": [30.0, None, 28.0],
            "hydro_mw": [-150.0, 200.0, 310.0],
            "thermal_mw": [500.0, 480.0, 470.0],
            "temperature_c": [8.1, 7.6, 7.9],
            "wind_kmh": [12.0, 15.3, 9.8],
            "humidity_pct": [70, 72, 75],
        }
    )


def test_valid_hourly_table_is_accepted():
    table = small_hourly_table()
    validated = validate_hourly(table)
    assert len(validated) == len(table)


def test_negative_consumption_is_rejected():
    table = small_hourly_table()
    table.loc[1, "consumption_mw"] = -40.0
    with pytest.raises(pandera.errors.SchemaErrors):
        validate_hourly(table)


def test_unknown_column_is_rejected():
    table = small_hourly_table()
    table["extra"] = 1
    with pytest.raises(pandera.errors.SchemaErrors):
        validate_hourly(table)
