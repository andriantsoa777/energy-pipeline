"""Clean each source, then join them into one hourly table."""

import pandas as pd

# The most reviewed publication wins when a timestamp has multiple versions.
NATURE_PRIORITY = {
    "Données définitives": 0,
    "Données consolidées": 1,
    "Données temps réel": 2,
}

CONSUMPTION_RENAME = {
    "consommation": "consumption_mw",
    "solaire": "solar_mw",
    "eolien": "wind_mw",
    "hydraulique": "hydro_mw",
    "thermique": "thermal_mw",
}
WEATHER_RENAME = {
    "temperature_2m": "temperature_c",
    "wind_speed_10m": "wind_kmh",
    "relative_humidity_2m": "humidity_pct",
}
HOURLY_COLUMNS = ["timestamp", *CONSUMPTION_RENAME.values(), *WEATHER_RENAME.values()]


def clean_consumption(raw: pd.DataFrame) -> pd.DataFrame:
    """Return one row per UTC hour with the mean power (MW) over that hour."""
    df = raw.copy()
    df["timestamp"] = pd.to_datetime(df["date_heure"], utc=True)
    for column in CONSUMPTION_RENAME:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df["priority"] = df["nature"].map(NATURE_PRIORITY).fillna(len(NATURE_PRIORITY))
    df = df.sort_values(["timestamp", "priority"], kind="stable").drop_duplicates(
        "timestamp", keep="first"
    )
    df = df.rename(columns=CONSUMPTION_RENAME)
    return (
        df.set_index("timestamp")[list(CONSUMPTION_RENAME.values())]
        .resample("1h")
        .mean()
        .dropna(subset=["consumption_mw"])
        .reset_index()
    )


def clean_weather(raw: pd.DataFrame) -> pd.DataFrame:
    """Return one row per UTC hour with temperature, wind and humidity."""
    df = raw.copy()
    df["timestamp"] = pd.to_datetime(df["time"], utc=True)
    for column in WEATHER_RENAME:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    df = df.rename(columns=WEATHER_RENAME)
    # A negative wind speed is a sensor error. Missing wind (NaN) is kept: "NaN < 0" is False.
    df = df[~(df["wind_kmh"] < 0)]
    return (
        df.dropna(subset=["temperature_c"])
        .drop_duplicates("timestamp", keep="first")
        .sort_values("timestamp")
        .loc[:, ["timestamp", *WEATHER_RENAME.values()]]
        .reset_index(drop=True)
    )


def build_hourly_table(consumption: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    """Join on UTC timestamps, dropping hours missing from either source."""
    return (
        consumption.merge(weather, on="timestamp", how="inner", validate="one_to_one")
        .loc[:, HOURLY_COLUMNS]
        .sort_values("timestamp")
        .reset_index(drop=True)
    )
