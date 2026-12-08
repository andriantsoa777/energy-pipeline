import pandas as pd
import pytest

from energy_pipeline import features


def invented_daily(days: int = 30) -> pd.DataFrame:
    """A daily table like daily_summary's: consumption rises by 10 MW per day from 3000."""
    dates = pd.date_range("2025-01-01", periods=days, freq="D")
    return pd.DataFrame(
        {
            "date": dates.date,
            "mean_mw": [3000.0 + 10 * i for i in range(days)],
            "mean_temperature_c": [10.0 - 0.1 * i for i in range(days)],
        }
    )


def test_build_daily_features_lags_use_previous_days_only():
    table = features.build_daily_features(invented_daily())
    first = table.iloc[0]

    # the first 7 days have no mean_mw_lag7, so the table starts on 8 January
    assert str(first["date"]) == "2025-01-08"
    assert first["mean_mw"] == 3070.0  # 8 January itself
    assert first["mean_mw_lag1"] == 3060.0  # 7 January
    assert first["mean_mw_lag7"] == 3000.0  # 1 January
    assert len(table) == 30 - 7


def test_time_split_keeps_the_past_for_training():
    table = features.build_daily_features(invented_daily())
    train, test = features.time_split(table, test_days=5)

    assert len(test) == 5
    assert len(train) == len(table) - 5
    assert train["date"].max() < test["date"].min()


def test_make_target_refuses_a_test_period_with_one_class():
    table = features.build_daily_features(invented_daily())
    train, test = features.time_split(table, test_days=5)

    # consumption only rises: every test day is above the training threshold
    with pytest.raises(ValueError, match="only one class"):
        features.make_target(train, test)
