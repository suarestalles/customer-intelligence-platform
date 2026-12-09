"""Run customer clustering experiments against the DuckDB warehouse."""

from pathlib import Path

import duckdb
import pandas as pd
from sklearn.cluster import KMeans

from pipelines.ml.customer_clustering import (
    evaluate_clustering_stability,
    evaluate_kmeans,
    evaluate_sample_stability,
    prepare_customer_features,
    profile_customer_clusters,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "warehouse" / "customer_intelligence.duckdb"


def load_customer_features() -> pd.DataFrame:
    """Load customer behavioral features from the dbt warehouse model."""
    if not DATABASE_PATH.exists():
        raise FileNotFoundError(f"DuckDB warehouse not found: {DATABASE_PATH}")

    with duckdb.connect(str(DATABASE_PATH), read_only=True) as connection:
        customers = connection.execute(
            """
            SELECT
                customer_unique_id,
                recency,
                frequency,
                monetary,
                segment
            FROM dbt_dev.customer_features
            ORDER BY customer_unique_id
            """
        ).fetchdf()

    return customers


def main() -> None:
    customers = load_customer_features()

    print(f"Warehouse: {DATABASE_PATH}")
    print(f"Customers loaded: {len(customers):,}")
    print("\nInput features:")
    print(customers[["recency", "frequency", "monetary"]].describe().round(2))

    scaled_features, _ = prepare_customer_features(customers)

    print("\nScaled feature shape:")
    print(scaled_features.shape)

    results = evaluate_kmeans(
        scaled_features,
        k_values=range(2, 9),
        random_state=42,
        n_init=20,
        silhouette_sample_size=10_000,
    )

    print("\nK-Means evaluation:")
    print(results.round(4).to_string(index=False))

    profiles = profile_customer_clusters(
        customers=customers,
        scaled_features=scaled_features,
    )

    print("\nCustomer cluster profiles:")
    print(profiles.round(2).to_string(index=False))

    stability = evaluate_clustering_stability(
        scaled_features,
        k_values=(4, 7),
        random_states=(21, 42, 63, 84, 105),
        n_init=20,
    )

    print("\nClustering stability:")
    print(stability.round(4).to_string(index=False))

    for k in (4, 7):
        model = KMeans(
            n_clusters=k,
            random_state=42,
            n_init=20,
        )

        labels = model.fit_predict(scaled_features)

        cluster_analysis = customers[
            ["customer_unique_id", "recency", "frequency", "monetary"]
        ].copy()

        cluster_analysis["cluster"] = labels

        summary = (
            cluster_analysis.groupby("cluster")
            .agg(
                customer_count=("customer_unique_id", "count"),
                recency_median=("recency", "median"),
                frequency_median=("frequency", "median"),
                monetary_median=("monetary", "median"),
                monetary_mean=("monetary", "mean"),
                historical_revenue=("monetary", "sum"),
            )
            .reset_index()
        )

        summary["customer_pct"] = summary["customer_count"] / len(cluster_analysis) * 100

        summary["revenue_pct"] = (
            summary["historical_revenue"] / cluster_analysis["monetary"].sum() * 100
        )

        print(f"\nBusiness analysis — K={k}")
        print(summary.round(2).to_string(index=False))

        comparison = pd.crosstab(
            pd.Series(labels, name="cluster"),
            customers["segment"],
        )

        distribution = (
            comparison.div(
                comparison.sum(axis=1),
                axis=0,
            )
            * 100
        )

        print(f"\nRFM comparison — K={k}: customer counts")
        print(comparison.to_string())

        print(f"\nRFM comparison — K={k}: cluster percentages")
        print(distribution.round(2).to_string())

    sample_stability = evaluate_sample_stability(
        customers=customers,
        k_values=(4, 7),
        random_states=(21, 42, 63, 84, 105),
        train_fraction=0.8,
        n_init=20,
    )

    print("\nSample-based clustering stability:")
    print(sample_stability.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
