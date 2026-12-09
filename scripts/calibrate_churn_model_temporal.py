from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline

from pipelines.ml.churn_model import ChurnModel
from pipelines.warehouse.database_config import Database

CALIBRATION_TRAIN_START = "2017-01-31"
CALIBRATION_TRAIN_END = "2017-06-30"
VALIDATION_DATE = "2017-09-30"

FINAL_TRAIN_START = "2017-01-31"
FINAL_TRAIN_END = "2017-09-30"

TEST_START = "2017-12-31"
TEST_END = "2018-05-31"


def load_snapshots(database: Database) -> pd.DataFrame:
    query = """
        SELECT
            snapshot_date,
            customer_unique_id,

            -- Existing features
            frequency,
            monetary,
            average_order_value,
            total_items,
            customer_lifetime_days,
            recency,

            -- New behavioral features
            orders_last_30_days,
            orders_last_90_days,
            orders_last_180_days,
            orders_previous_90_days,

            spend_last_30_days,
            spend_last_90_days,
            spend_last_180_days,
            spend_previous_90_days,

            churn

        FROM analytics.customer_churn_snapshots
    """

    columns = [
        "snapshot_date",
        "customer_unique_id",
        "frequency",
        "monetary",
        "average_order_value",
        "total_items",
        "customer_lifetime_days",
        "recency",
        "orders_last_30_days",
        "orders_last_90_days",
        "orders_last_180_days",
        "orders_previous_90_days",
        "spend_last_30_days",
        "spend_last_90_days",
        "spend_last_180_days",
        "spend_previous_90_days",
        "churn",
    ]

    dataset = pd.DataFrame(
        database.query(query),
        columns=columns,
    )

    dataset["snapshot_date"] = pd.to_datetime(dataset["snapshot_date"])

    return dataset


def get_features(dataset: pd.DataFrame) -> pd.DataFrame:
    return dataset[ChurnModel.FEATURES]


def print_distribution(
    name: str,
    dataset: pd.DataFrame,
) -> None:
    distribution = dataset["churn"].value_counts().sort_index()

    print(f"\n{name}")
    print(f"Rows: {len(dataset):,}")
    print(f"Unique customers: {dataset['customer_unique_id'].nunique():,}")
    print(f"Retained: {distribution.get(0, 0):,}")
    print(f"Churned: {distribution.get(1, 0):,}")


def retention_probabilities(
    model: Pipeline,
    features: pd.DataFrame,
) -> pd.Series:
    probabilities = model.predict_proba(features)
    classes = list(model.classes_)
    retention_index = classes.index(0)

    return pd.Series(
        probabilities[:, retention_index],
        index=features.index,
    )


def evaluate_threshold(
    y_true: pd.Series,
    probabilities: pd.Series,
    threshold: float,
) -> dict[str, float]:
    actual_retention = (y_true == 0).astype(int)

    predicted_retention = (probabilities >= threshold).astype(int)

    return {
        "threshold": threshold,
        "precision": float(
            precision_score(
                actual_retention,
                predicted_retention,
                zero_division=0,
            )
        ),
        "recall": float(
            recall_score(
                actual_retention,
                predicted_retention,
                zero_division=0,
            )
        ),
        "f1": float(
            f1_score(
                actual_retention,
                predicted_retention,
                zero_division=0,
            )
        ),
        "predicted_retained": int(predicted_retention.sum()),
        "true_positives": int(((predicted_retention == 1) & (actual_retention == 1)).sum()),
        "false_positives": int(((predicted_retention == 1) & (actual_retention == 0)).sum()),
    }


def select_threshold(
    y_validation: pd.Series,
    probabilities: pd.Series,
) -> float:
    results = [
        evaluate_threshold(
            y_validation,
            probabilities,
            threshold,
        )
        for threshold in ChurnModel.THRESHOLDS
    ]

    print("\nVALIDATION THRESHOLD ANALYSIS")
    print(
        f"{'Threshold':>10} "
        f"{'Precision':>10} "
        f"{'Recall':>10} "
        f"{'F1':>10} "
        f"{'Predicted':>11} "
        f"{'TP':>7} "
        f"{'FP':>7}"
    )

    for result in results:
        print(
            f"{result['threshold']:>10.4f} "
            f"{result['precision']:>10.4f} "
            f"{result['recall']:>10.4f} "
            f"{result['f1']:>10.4f} "
            f"{result['predicted_retained']:>11.0f} "
            f"{result['true_positives']:>7.0f} "
            f"{result['false_positives']:>7.0f}"
        )

    best = max(
        results,
        key=lambda result: (
            result["f1"],
            result["precision"],
        ),
    )

    print(f"\nSelected threshold by validation F1: {best['threshold']:.4f}")

    return best["threshold"]


def evaluate_predictions(
    name: str,
    y_true: pd.Series,
    probabilities: pd.Series,
    threshold: float,
) -> None:
    actual_retention = (y_true == 0).astype(int)
    actual_churn = (y_true == 1).astype(int)

    predicted_retention = (probabilities >= threshold).astype(int)

    predicted_churn = 1 - predicted_retention

    print(f"\n{name}")
    print(f"Rows: {len(y_true):,}")
    print(f"Threshold: {threshold:.4f}")

    print(
        "Retention precision: "
        f"{precision_score(actual_retention, predicted_retention, zero_division=0):.6f}"
    )
    print(
        "Retention recall: "
        f"{recall_score(actual_retention, predicted_retention, zero_division=0):.6f}"
    )
    print(f"Retention F1: {f1_score(actual_retention, predicted_retention, zero_division=0):.6f}")
    print(f"Retention AP: {average_precision_score(actual_retention, probabilities):.6f}")
    print(f"Churn ROC-AUC: {roc_auc_score(actual_churn, 1 - probabilities):.6f}")
    print(f"Balanced accuracy: {balanced_accuracy_score(y_true, predicted_churn):.6f}")
    print(f"Predicted retained: {predicted_retention.sum():,}")
    print(
        "True retained identified: "
        f"{((predicted_retention == 1) & (actual_retention == 1)).sum():,}"
    )
    print(
        "Churn incorrectly predicted retained: "
        f"{((predicted_retention == 1) & (actual_retention == 0)).sum():,}"
    )


def main() -> None:
    database = Database(Path("data/warehouse/customer_intelligence.duckdb"))
    dataset = load_snapshots(database)

    calibration_train = dataset[
        dataset["snapshot_date"].between(
            CALIBRATION_TRAIN_START,
            CALIBRATION_TRAIN_END,
        )
    ].copy()

    validation = dataset[dataset["snapshot_date"] == VALIDATION_DATE].copy()

    final_train = dataset[
        dataset["snapshot_date"].between(
            FINAL_TRAIN_START,
            FINAL_TRAIN_END,
        )
    ].copy()

    test = dataset[
        dataset["snapshot_date"].between(
            TEST_START,
            TEST_END,
        )
    ].copy()

    for name, part in [
        ("CALIBRATION TRAIN", calibration_train),
        ("VALIDATION", validation),
        ("FINAL TRAIN", final_train),
        ("FINAL TEST", test),
    ]:
        if part.empty or part["churn"].nunique() != 2:
            raise ValueError(f"{name} must be non-empty and contain both classes.")

        print_distribution(name, part)

    # Phase 1: fit on January-June and calibrate on September.
    calibration_model = ChurnModel._build_model()

    calibration_model.fit(
        get_features(calibration_train),
        calibration_train["churn"].astype(int),
    )

    validation_probabilities = retention_probabilities(
        calibration_model,
        get_features(validation),
    )

    threshold = select_threshold(
        validation["churn"].astype(int),
        validation_probabilities,
    )

    # Phase 2: refit on January-September.
    final_model = ChurnModel._build_model()

    final_model.fit(
        get_features(final_train),
        final_train["churn"].astype(int),
    )

    test_features = get_features(test)
    test_labels = test["churn"].astype(int)

    test_probabilities = retention_probabilities(
        final_model,
        test_features,
    )

    # Evaluate both the default threshold and calibrated threshold.
    evaluate_predictions(
        "FINAL TEST - DEFAULT THRESHOLD",
        test_labels,
        test_probabilities,
        0.5,
    )

    evaluate_predictions(
        "FINAL TEST - CALIBRATED THRESHOLD",
        test_labels,
        test_probabilities,
        threshold,
    )

    evaluate_by_snapshot(
        test,
        test_probabilities,
        threshold,
    )

    # Separate test records for known and previously unseen customers.
    training_customers = set(final_train["customer_unique_id"].unique())

    known_mask = test["customer_unique_id"].isin(training_customers)

    new_mask = ~known_mask

    for name, mask in [
        ("KNOWN CUSTOMERS", known_mask),
        ("NEW CUSTOMERS", new_mask),
    ]:
        if not mask.any():
            print(f"\n{name}: no records available.")
            continue

        evaluate_predictions(
            name,
            test_labels.loc[mask],
            test_probabilities.loc[mask],
            threshold,
        )

    print("\nCalibration completed.")
    print("The final model was evaluated in memory only; no model artifact was overwritten.")


def evaluate_by_snapshot(
    test: pd.DataFrame,
    probabilities: pd.Series,
    threshold: float,
) -> None:
    print("\nMONTHLY TEST PERFORMANCE")
    print(
        f"{'Snapshot':<12}"
        f"{'Rows':>10}"
        f"{'Retained':>10}"
        f"{'Precision':>12}"
        f"{'Recall':>10}"
        f"{'F1':>10}"
        f"{'AP':>10}"
    )

    for snapshot_date, group in test.groupby("snapshot_date"):
        indices = group.index

        y_true = group["churn"].astype(int)
        retention_probabilities = probabilities.loc[indices]

        actual_retention = (y_true == 0).astype(int)

        predicted_retention = (retention_probabilities >= threshold).astype(int)

        print(
            f"{snapshot_date:%Y-%m-%d} "
            f"{len(group):>10,}"
            f"{actual_retention.sum():>10,}"
            f"{precision_score(actual_retention, predicted_retention, zero_division=0):>12.4f}"
            f"{recall_score(actual_retention, predicted_retention, zero_division=0):>10.4f}"
            f"{f1_score(actual_retention, predicted_retention, zero_division=0):>10.4f}"
            f"{average_precision_score(actual_retention, retention_probabilities):>10.4f}"
        )


if __name__ == "__main__":
    main()
