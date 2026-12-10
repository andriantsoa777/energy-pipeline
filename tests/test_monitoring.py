from datetime import UTC, datetime

import numpy as np
import pandas as pd

from energy_pipeline.monitoring import (
    cluster_shares,
    completeness,
    failed_checks,
    freshness,
    split_reference_current,
)


def hourly(start: str, hours: int) -> pd.DataFrame:
    return pd.DataFrame({"timestamp": pd.date_range(start, periods=hours, freq="1h", tz="UTC")})


def test_freshness_ok_when_recent():
    table = hourly("2026-01-01", 24)  # last row: 1 January, 23:00
    result = freshness(table, now=datetime(2026, 1, 2, 11, 0, tzinfo=UTC))
    assert result["age_hours"] == 12.0
    assert result["ok"]


# Exercise A ------------------------------------------------------------------------------


def test_freshness_fails_when_last_row_is_nine_days_old():
    table = hourly("2026-01-01", 24)  # last row: 1 January, 23:00
    result = freshness(table, now=datetime(2026, 1, 10, 23, 0, tzinfo=UTC))
    assert result["age_hours"] == 9 * 24
    assert not result["ok"]


def test_completeness_counts_two_missing_days_near_the_end():
    table = hourly("2026-01-01", 40 * 24)  # 40 full days, last row 9 February 23:00
    end = table["timestamp"].max()
    gap = (table["timestamp"] > end - pd.Timedelta(days=5)) & (
        table["timestamp"] <= end - pd.Timedelta(days=3)
    )
    result = completeness(table[~gap])
    assert result["expected_hours"] == 30 * 24
    assert result["missing_hours"] == 48
    assert result["missing_share"] == round(48 / 720, 4)
    assert not result["ok"]  # 6.7 % of hours missing, above the 2 % allowed


def test_completeness_ok_when_nothing_is_missing():
    result = completeness(hourly("2026-01-01", 40 * 24))
    assert result["missing_hours"] == 0
    assert result["ok"]


def summary(fresh: bool, complete: bool, drifted: bool) -> dict:
    return {
        "freshness": {"ok": fresh, "age_hours": 10.0 if fresh else 216.0},
        "completeness": {"ok": complete, "missing_hours": 0 if complete else 48},
        "drift": {"temperature_c": {"score": 0.9 if drifted else 0.01, "drifted": drifted}},
    }


def test_failed_checks_one_message_when_only_freshness_fails():
    problems = failed_checks(summary(fresh=False, complete=True, drifted=False))
    assert len(problems) == 1
    assert problems[0].startswith("data is stale")


def test_failed_checks_nothing_when_only_drift_is_flagged():
    assert failed_checks(summary(fresh=True, complete=True, drifted=True)) == []


def test_failed_checks_two_messages_when_stale_and_incomplete():
    problems = failed_checks(summary(fresh=False, complete=False, drifted=False))
    assert len(problems) == 2
    assert "48 hours missing" in problems[1]


# The reference period and exercise D ---------------------------------------------------


def test_reference_is_the_same_days_one_year_earlier():
    table = hourly("2025-01-01", 400 * 24)
    reference, current = split_reference_current(table, days=30)
    assert len(reference) == len(current) == 30 * 24
    shift = current["timestamp"].min() - reference["timestamp"].min()
    assert shift == pd.Timedelta(days=365)


class FirstHourAboveMean:
    """A stand-in clustering model: cluster 1 when the day starts above its mean."""

    def predict(self, profiles: pd.DataFrame) -> np.ndarray:
        return (profiles["h00"] > 1).astype(int).to_numpy()


def test_cluster_shares_per_period():
    def days(start: str, n: int, night_high: bool) -> pd.DataFrame:
        table = hourly(start, n * 24)
        local_hour = table["timestamp"].dt.tz_convert("Europe/Paris").dt.hour
        high = local_hour < 6 if night_high else local_hour >= 6
        table["consumption_mw"] = np.where(high, 6000.0, 4000.0)
        return table

    reference = days("2025-01-01", 4, night_high=False)
    current = pd.concat([days("2026-01-01", 2, night_high=False), days("2026-01-03", 2, True)])
    shares = cluster_shares(reference, current, FirstHourAboveMean())
    # complete local days only: the first UTC day starts at 01:00 in Paris and is left out
    assert shares["reference"] == {"0": 1.0}
    assert set(shares["current"]) == {"0", "1"}
    assert sum(shares["current"].values()) == 1.0
