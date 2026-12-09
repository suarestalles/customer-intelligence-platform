from pathlib import Path
from typing import Protocol

import pandas as pd
from sklearn.dummy import DummyClassifier

from pipelines.ml.churn_model import ChurnModel
from pipelines.warehouse.database_config import Database


class TrainableModel(Protocol):
    def fit(
        self,
        X: pd.DataFrame,
        y: pd.Series,
    ) -> object: ...


TRAIN_START = "2017-01-31"
TRAIN_END = "2017-09-30"

TEST_START = "2017-12-31"
TEST_END = "2018-05-31"


def load_snapshots(
    database: Database,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    query = """
        SELECT
            snapshot_date,
            customer_unique_id,
            frequency,
            monetary,
            average_order_value,
            total_items,
            customer_lifetime_days,
            recency,
            churn
        FROM analytics.customer_churn_snapshots
        WHERE
            (
                snapshot_date BETWEEN
                    DATE '2017-01-31' AND DATE '2017-09-30'
            )
            OR
            (
                snapshot_date BETWEEN
                    DATE '2017-12-31' AND DATE '2018-05-31'
            )
        ORDER BY snapshot_date, customer_unique_id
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
        "churn",
    ]

    dataset = pd.DataFrame(
        database.query(query),
        columns=columns,
    )

    dataset["snapshot_date"] = pd.to_datetime(dataset["snapshot_date"])

    train = dataset[
        dataset["snapshot_date"].between(
            TRAIN_START,
            TRAIN_END,
        )
    ].copy()

    test = dataset[
        dataset["snapshot_date"].between(
            TEST_START,
            TEST_END,
        )
    ].copy()

    return train, test


def print_dataset_summary(
    name: str,
    dataset: pd.DataFrame,
) -> None:
    distribution = dataset["churn"].value_counts().sort_index()

    print(f"\n{name}")
    print(f"Rows: {len(dataset):,}")
    print(f"Unique customers: {dataset['customer_unique_id'].nunique():,}")
    print(f"Retained: {distribution.get(0, 0):,}")
    print(f"Churned: {distribution.get(1, 0):,}")

    print("\nDistribution by snapshot:")
    print(
        dataset.groupby("snapshot_date")["churn"]
        .value_counts()
        .unstack(fill_value=0)
        .rename(columns={0: "retained", 1: "churned"})
        .to_string()
    )


def evaluate_model(
    name: str,
    model: TrainableModel,
    x_train: pd.DataFrame,
    y_train: pd.Series,
    x_test: pd.DataFrame,
    y_test: pd.Series,
) -> None:
    model.fit(x_train, y_train)

    metrics = ChurnModel._evaluate(
        model,
        x_test,
        y_test,
    )

    print(f"\n{name}")

    for metric, value in metrics.items():
        print(f"  {metric}: {value:.6f}")


def main() -> None:
    database = Database(Path("data/warehouse/customer_intelligence.duckdb"))

    train, test = load_snapshots(database)

    if train.empty or test.empty:
        raise ValueError("Training or test dataset is empty.")

    churn_model = ChurnModel(model_path=Path("data/models/churn_model.joblib"))

    features = churn_model.FEATURES

    x_train = train[features]
    y_train = train["churn"].astype(int)

    x_test = test[features]
    y_test = test["churn"].astype(int)

    if y_train.nunique() != 2:
        raise ValueError("Training data must contain both churn classes.")

    if y_test.nunique() != 2:
        raise ValueError("Test data must contain both churn classes.")

    print_dataset_summary("TRAINING DATA", train)
    print_dataset_summary("TEST DATA", test)

    models = [
        (
            "DUMMY",
            DummyClassifier(strategy="most_frequent"),
        ),
        (
            "UNWEIGHTED",
            ChurnModel._build_model(),
        ),
        (
            "BALANCED",
            ChurnModel._build_model(class_weight="balanced"),
        ),
    ]

    print("\nTEMPORAL MODEL COMPARISON")

    for name, model in models:
        evaluate_model(
            name,
            model,
            x_train,
            y_train,
            x_test,
            y_test,
        )


if __name__ == "__main__":
    main()
