import pandas as pd
import pytest

from energy_pipeline.kpis import daily_summary, longest_high_demand_streak, thermosensitivity


def hourly_day(day: str, consumption: list[float], temperature: float = 10.0) -> pd.DataFrame:
    """24 hours of one local (Paris) day, given as 24 consumption values."""
    local = pd.date_range(day, periods=24, freq="1h", tz="Europe/Paris")
    return pd.DataFrame(
        {
            "timestamp": local.tz_convert("UTC"),
            "consumption_mw": consumption,
            "solar_mw": 100.0,
            "wind_mw": 50.0,
            "hydro_mw": 350.0,
            "thermal_mw": 0.0,
            "temperature_c": temperature,
            "wind_kmh": 10.0,
            "humidity_pct": 60.0,
        }
    )


def test_daily_summary_peak_energy_and_share():
    consumption = [2000.0] * 24
    consumption[19] = 4000.0  # peak at 19:00 local time
    daily = daily_summary(hourly_day("2025-01-15", consumption))

    assert len(daily) == 1
    row = daily.iloc[0]
    assert row["peak_mw"] == 4000.0
    assert row["peak_hour"] == 19
    assert row["energy_gwh"] == pytest.approx(50.0)  # 23 * 2000 + 4000 MWh
    assert row["renewable_share"] == pytest.approx(24 * 500 / 50_000)


def test_summer_day_gives_one_row_dated_in_local_time():
    # In July Paris is UTC+2: this local day runs from 22:00 UTC on 30 June to 21:00 UTC.
    daily = daily_summary(hourly_day("2025-07-01", [3000.0] * 24))

    assert len(daily) == 1
    assert str(daily.iloc[0]["date"]) == "2025-07-01"
    assert daily.iloc[0]["hours"] == 24


def test_incomplete_day_is_dropped():
    complete = hourly_day("2025-01-15", [2000.0] * 24)
    partial = hourly_day("2025-01-16", [2000.0] * 24).head(5)
    daily = daily_summary(pd.concat([complete, partial], ignore_index=True))

    assert [str(d) for d in daily["date"]] == ["2025-01-15"]


def test_thermosensitivity_uses_cold_days_only():
    # The 25 degree day is above the 15 degree heating threshold, so it is left out of the
    # fit: its 9999 MW (air conditioning, or an outlier) cannot bend the heating slope.
    daily = pd.DataFrame(
        {
            "mean_temperature_c": [0.0, 5.0, 10.0, 25.0],
            "mean_mw": [5000.0, 4500.0, 4000.0, 9999.0],
        }
    )
    assert thermosensitivity(daily) == pytest.approx(100.0)


def test_longest_high_demand_streak_counts_consecutive_days_only():
    dates = pd.to_datetime(
        ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04", "2025-01-06", "2025-01-07"]
    ).date
    daily = pd.DataFrame({"date": dates, "mean_mw": [6000, 6000, 4000, 6000, 6000, 6000]})

    # 4 and 6 January are both high, but 5 January is missing: the streak is broken.
    assert longest_high_demand_streak(daily, threshold_mw=5000) == 2
    assert longest_high_demand_streak(daily, threshold_mw=7000) == 0
