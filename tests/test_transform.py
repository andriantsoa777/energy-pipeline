from pathlib import Path

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from energy_pipeline.transform import (
    HOURLY_COLUMNS,
    build_hourly_table,
    clean_consumption,
    clean_weather,
)


def raw_consumption(rows):
    """rows: list of (date_heure, nature, consommation)."""
    df = pd.DataFrame(rows, columns=["date_heure", "nature", "consommation"])
    for column in ["thermique", "eolien", "solaire", "hydraulique"]:
        df[column] = 10
    return df


def raw_weather(rows):
    return pd.DataFrame(
        rows, columns=["time", "temperature_2m", "wind_speed_10m", "relative_humidity_2m"]
    )


def test_clean_consumption_averages_within_the_hour():
    raw = raw_consumption(
        [
            ("2025-01-01T00:00:00+00:00", "Données définitives", 3000),
            ("2025-01-01T00:30:00+00:00", "Données définitives", 4000),
        ]
    )
    assert clean_consumption(raw).loc[0, "consumption_mw"] == 3500.0


@pytest.mark.parametrize("reverse", [False, True])
def test_clean_consumption_prefers_consolidated(reverse):
    rows = [
        ("2025-01-01T00:00:00+00:00", "Données temps réel", 9999),
        ("2025-01-01T00:00:00+00:00", "Données consolidées", 3000),
    ]
    result = clean_consumption(raw_consumption(rows[::-1] if reverse else rows))
    assert len(result) == 1
    assert result.loc[0, "consumption_mw"] == 3000.0


def test_clean_consumption_converts_text_numbers():
    raw = raw_consumption([("2025-01-01T00:00:00+00:00", "Données définitives", "3000")])
    result = clean_consumption(raw)
    assert result.loc[0, "consumption_mw"] == 3000.0
    assert pd.api.types.is_numeric_dtype(result["consumption_mw"])


def test_clean_consumption_prefers_definitive_over_other_versions():
    raw = raw_consumption(
        [
            ("2025-01-01T00:00:00+00:00", "inconnue", 9999),
            ("2025-01-01T00:00:00+00:00", "Données consolidées", 4000),
            ("2025-01-01T00:00:00+00:00", "Données définitives", 3000),
        ]
    )
    assert clean_consumption(raw).loc[0, "consumption_mw"] == 3000.0


def test_clean_consumption_drops_hours_without_numeric_consumption():
    raw = raw_consumption(
        [
            ("2025-01-01T00:00:00+00:00", "Données définitives", "invalide"),
            ("2025-01-01T02:00:00+00:00", "Données définitives", 3000),
        ]
    )
    result = clean_consumption(raw)
    assert result["timestamp"].tolist() == [pd.Timestamp("2025-01-01T02:00:00Z")]


def test_clean_consumption_does_not_modify_raw_and_is_repeatable():
    raw = raw_consumption([("2025-01-01T00:00:00+00:00", "Données définitives", "3000")])
    original = raw.copy(deep=True)
    result = clean_consumption(raw)
    assert_frame_equal(raw, original)
    assert_frame_equal(clean_consumption(raw), result)


def test_clean_consumption_keeps_24_utc_hours_on_spring_clock_change():
    times = pd.date_range("2025-03-30T00:00", periods=48, freq="30min", tz="UTC")
    raw = raw_consumption([(time, "Données définitives", 3000) for time in times])
    result = clean_consumption(raw)
    assert len(result) == 24
    assert result["timestamp"].nunique() == 24
    assert str(result["timestamp"].dt.tz) == "UTC"
    assert result["timestamp"].diff().dropna().dt.total_seconds().eq(3600).all()


def test_clean_consumption_normalizes_timezones_before_deduplication():
    raw = raw_consumption(
        [
            ("2025-01-01T01:00:00+01:00", "Données temps réel", 9999),
            ("2025-01-01T00:00:00+00:00", "Données définitives", 3000),
        ]
    )
    result = clean_consumption(raw)
    assert len(result) == 1
    assert result.loc[0, "timestamp"] == pd.Timestamp("2025-01-01T00:00:00Z")
    assert result.loc[0, "consumption_mw"] == 3000.0


def test_clean_weather_converts_sorts_deduplicates_and_drops_invalid_temperatures():
    raw = raw_weather(
        [
            ("2025-01-01T02:00:00Z", "12", "8", "60"),
            ("2025-01-01T00:00:00Z", "invalide", "9", "65"),
            ("2025-01-01T01:00:00Z", "10", "7", "70"),
            ("2025-01-01T01:00:00Z", "20", "4", "40"),
            ("2025-01-01T00:00:00Z", "9", "6", "75"),
        ]
    )
    raw["unused"] = "ignored"
    original = raw.copy(deep=True)
    result = clean_weather(raw)
    assert list(result) == ["timestamp", "temperature_c", "wind_kmh", "humidity_pct"]
    assert result["timestamp"].is_monotonic_increasing
    assert result["timestamp"].is_unique
    assert str(result["timestamp"].dt.tz) == "UTC"
    assert result["temperature_c"].tolist() == [9.0, 10.0, 12.0]
    assert result["wind_kmh"].tolist() == [6, 7, 8]
    assert result["humidity_pct"].tolist() == [75, 70, 60]
    assert_frame_equal(raw, original)
    assert_frame_equal(clean_weather(raw), result)


def test_clean_weather_drops_negative_wind_speed():
    raw = raw_weather(
        [
            ("2025-01-01T00:00:00Z", "9", "6", "75"),
            ("2025-01-01T01:00:00Z", "10", "-3", "70"),
            ("2025-01-01T02:00:00Z", "11", "0", "65"),
            ("2025-01-01T03:00:00Z", "12", None, "60"),
        ]
    )
    result = clean_weather(raw)
    assert result["timestamp"].dt.hour.tolist() == [0, 2, 3]
    assert result["wind_kmh"].iloc[:2].tolist() == [6.0, 0.0]  # zero wind is valid
    assert result["wind_kmh"].isna().iloc[2]  # missing wind is kept


def test_clean_weather_keeps_missing_wind_and_humidity():
    raw = raw_weather([("2025-01-01T01:00:00+01:00", "10", "invalide", None)])
    result = clean_weather(raw)
    assert result.loc[0, "timestamp"] == pd.Timestamp("2025-01-01T00:00:00Z")
    assert pd.isna(result.loc[0, "wind_kmh"])
    assert pd.isna(result.loc[0, "humidity_pct"])


def test_build_hourly_table_inner_join_sorts_columns_and_preserves_inputs():
    consumption = clean_consumption(
        raw_consumption(
            [(f"2025-01-01T0{hour}:00:00Z", "Données définitives", 3000) for hour in [0, 1, 2]]
        )
    ).iloc[::-1]
    weather = clean_weather(
        raw_weather([(f"2025-01-01T0{hour}:00:00Z", 10, 5, 70) for hour in [1, 2, 3]])
    )
    originals = consumption.copy(deep=True), weather.copy(deep=True)
    result = build_hourly_table(consumption, weather)
    assert list(result) == HOURLY_COLUMNS
    assert result["timestamp"].tolist() == list(
        pd.date_range("2025-01-01T01:00:00Z", periods=2, freq="1h")
    )
    assert_frame_equal(consumption, originals[0])
    assert_frame_equal(weather, originals[1])


@pytest.mark.parametrize("duplicate_source", ["consumption", "weather"])
def test_build_hourly_table_rejects_duplicate_timestamps(duplicate_source):
    consumption = clean_consumption(
        raw_consumption([("2025-01-01T00:00:00Z", "Données définitives", 3000)])
    )
    weather = clean_weather(raw_weather([("2025-01-01T00:00:00Z", 10, 5, 70)]))
    if duplicate_source == "consumption":
        consumption = pd.concat([consumption, consumption], ignore_index=True)
    else:
        weather = pd.concat([weather, weather], ignore_index=True)
    with pytest.raises(pd.errors.MergeError, match="not a one-to-one merge"):
        build_hourly_table(consumption, weather)


def test_build_hourly_table_without_shared_hours_returns_empty_schema():
    consumption = clean_consumption(
        raw_consumption([("2025-01-01T00:00:00Z", "Données définitives", 3000)])
    )
    weather = clean_weather(raw_weather([("2025-01-02T00:00:00Z", 10, 5, 70)]))
    result = build_hourly_table(consumption, weather)
    assert result.empty
    assert list(result) == HOURLY_COLUMNS


def test_frozen_data_produces_expected_hourly_table():
    data_dir = Path(__file__).resolve().parents[1] / "data" / "frozen"
    consumption = clean_consumption(pd.read_csv(data_dir / "consumption_paca.csv", sep=";"))
    weather = clean_weather(pd.read_csv(data_dir / "weather_marseille.csv"))
    result = build_hourly_table(consumption, weather)
    assert result.shape == (18190, 9)
    assert result["timestamp"].is_unique
    assert result["timestamp"].is_monotonic_increasing
    assert str(result["timestamp"].dt.tz) == "UTC"
    assert result["consumption_mw"].iloc[:3].tolist() == [3480.0, 3410.5, 3250.5]
