from pathlib import Path

import duckdb

from pipelines.ml.churn_model import ChurnModel

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = PROJECT_ROOT / "data" / "warehouse" / "customer_intelligence.duckdb"
MODEL_PATH = PROJECT_ROOT / "data" / "models" / "churn_model.joblib"


def main() -> None:
    with duckdb.connect(str(DATABASE_PATH), read_only=True) as connection:
        data = connection.execute("""
            SELECT *
            FROM analytics.customer_churn_dataset
        """).fetchdf()

    print(f"Dataset rows: {len(data):,}")
    print("\nClass distribution:")
    print(data["churn"].value_counts().sort_index())

    model = ChurnModel(MODEL_PATH)
    metrics = model.train(data)

    print("\nModel comparison:")

    for model_name in ["dummy", "unweighted", "balanced"]:
        print(f"\n{model_name.upper()}")

        for metric_name, value in metrics.items():
            if metric_name.startswith(f"{model_name}_"):
                name = metric_name.removeprefix(f"{model_name}_")
                print(f"  {name}: {value:.4f}")

    print("\nUNWEIGHTED THRESHOLD ANALYSIS")
    print(
        f"{'Threshold':>10} "
        f"{'Precision':>12} "
        f"{'Recall':>10} "
        f"{'F1':>10} "
        f"{'Predicted':>12} "
        f"{'False Pos.':>12} "
        f"{'True Pos.':>10}"
    )

    for threshold in model.THRESHOLDS:
        prefix = f"threshold_{threshold:g}"

        print(
            f"{threshold:>10.4f} "
            f"{metrics[f'{prefix}_precision']:>12.4f} "
            f"{metrics[f'{prefix}_recall']:>10.4f} "
            f"{metrics[f'{prefix}_f1']:>10.4f} "
            f"{metrics[f'{prefix}_predicted_retained']:>12.0f} "
            f"{metrics[f'{prefix}_false_positives']:>12.0f} "
            f"{metrics[f'{prefix}_true_positives']:>10.0f}"
        )

    print(f"\nSaved model: {MODEL_PATH}")


if __name__ == "__main__":
    main()
