"""Exercise F of TP4: what are the clusters?

python -m energy_pipeline.describe_clusters

Loads the registered clustering (k = 2) and the k-means run with k = 4, crosses their labels
with the month and with weekday/weekend, and saves the mean daily profile of each cluster in
reports/. Run `python -m energy_pipeline.train cluster` first.
"""

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import mlflow  # noqa: E402
import pandas as pd  # noqa: E402

from energy_pipeline import features  # noqa: E402
from energy_pipeline.config import PROJECT_ROOT  # noqa: E402
from energy_pipeline.train import CLUSTERING_NAME, TRACKING_URI, load_hourly  # noqa: E402

REPORTS = PROJECT_ROOT / "reports"


def describe(model, profiles: pd.DataFrame, title: str, filename: str) -> pd.Series:
    dates = pd.to_datetime(profiles.index)
    labels = pd.Series(model.predict(profiles), index=dates, name="cluster")
    day_type = pd.Series(
        ["weekend" if d >= 5 else "weekday" for d in labels.index.dayofweek],
        index=labels.index,
        name="day",
    )
    print(f"\n=== {title}: days per cluster")
    print(labels.value_counts().sort_index().to_string())
    print("\nmonth x cluster")
    print(pd.crosstab(labels.index.month.rename("month"), labels).to_string())
    print("\nweekday/weekend x cluster (share of each day type)")
    print(pd.crosstab(day_type, labels, normalize="index").round(2).to_string())

    means = profiles.groupby(labels.values).mean()
    fig, ax = plt.subplots(figsize=(8, 4))
    for cluster, row in means.iterrows():
        count = int((labels == cluster).sum())
        ax.plot(range(24), row.values, marker="o", ms=3, label=f"cluster {cluster} ({count} days)")
    ax.axhline(1.0, color="grey", lw=0.8, ls="--")
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("local hour (Europe/Paris)")
    ax.set_ylabel("consumption / mean of the day")
    ax.set_title(title)
    ax.legend()
    fig.tight_layout()
    REPORTS.mkdir(exist_ok=True)
    fig.savefig(REPORTS / filename, dpi=120)
    plt.close(fig)
    return labels


def main() -> None:
    mlflow.set_tracking_uri(TRACKING_URI)
    profiles = features.daily_profiles(load_hourly())

    registered = mlflow.sklearn.load_model(f"models:/{CLUSTERING_NAME}/latest")
    describe(registered, profiles, "Registered clustering (k-means, k = 2)", "clusters_k2.png")

    runs = mlflow.search_runs(
        experiment_names=["daily-profiles"],
        filter_string="params.model = 'kmeans' and params.n_clusters = '4'",
        order_by=["start_time DESC"],
    )
    run_id = runs.iloc[0]["run_id"]
    k4 = mlflow.sklearn.load_model(f"runs:/{run_id}/model")
    describe(k4, profiles, f"k-means, k = 4 (run {run_id[:8]})", "clusters_k4.png")


if __name__ == "__main__":
    main()
