# mypy: disable-error-code="import-untyped"
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


class ChurnModel:
    FEATURES = [
        # Lifetime behavior
        "frequency",
        "monetary",
        "average_order_value",
        "total_items",
        "customer_lifetime_days",
        "recency",
        # Recent purchase frequency
        "orders_last_30_days",
        "orders_last_90_days",
        "orders_last_180_days",
        "orders_previous_90_days",
        # Recent spending behavior
        "spend_last_30_days",
        "spend_last_90_days",
        "spend_last_180_days",
        "spend_previous_90_days",
    ]

    THRESHOLDS = (
        0.001,
        0.0025,
        0.005,
        0.01,
        0.02,
        0.05,
        0.1,
        0.2,
        0.5,
    )

    def __init__(self, model_path: Path) -> None:
        self.model_path = model_path

    @staticmethod
    def _build_model(class_weight: str | None = None) -> Pipeline:
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "classifier",
                    LogisticRegression(
                        max_iter=1000,
                        random_state=42,
                        class_weight=class_weight,
                    ),
                ),
            ]
        )

    @staticmethod
    def _evaluate(
        model: Any,
        X_test: pd.DataFrame,
        y_test: pd.Series,
    ) -> dict[str, float]:
        predictions = model.predict(X_test)
        probabilities = model.predict_proba(X_test)

        classes = list(model.classes_)
        retention_index = classes.index(0)
        churn_index = classes.index(1)

        retention_probabilities = probabilities[:, retention_index]
        churn_probabilities = probabilities[:, churn_index]

        matrix = confusion_matrix(
            y_test,
            predictions,
            labels=[0, 1],
        )

        return {
            "accuracy": float(accuracy_score(y_test, predictions)),
            "balanced_accuracy": float(balanced_accuracy_score(y_test, predictions)),
            "retention_precision": float(
                precision_score(
                    y_test,
                    predictions,
                    pos_label=0,
                    zero_division=0,
                )
            ),
            "retention_recall": float(
                recall_score(
                    y_test,
                    predictions,
                    pos_label=0,
                    zero_division=0,
                )
            ),
            "retention_f1": float(
                f1_score(
                    y_test,
                    predictions,
                    pos_label=0,
                    zero_division=0,
                )
            ),
            "retention_average_precision": float(
                average_precision_score(
                    (y_test == 0).astype(int),
                    retention_probabilities,
                )
            ),
            "churn_precision": float(
                precision_score(
                    y_test,
                    predictions,
                    pos_label=1,
                    zero_division=0,
                )
            ),
            "churn_recall": float(
                recall_score(
                    y_test,
                    predictions,
                    pos_label=1,
                    zero_division=0,
                )
            ),
            "churn_f1": float(
                f1_score(
                    y_test,
                    predictions,
                    pos_label=1,
                    zero_division=0,
                )
            ),
            "churn_roc_auc": float(
                roc_auc_score(
                    y_test,
                    churn_probabilities,
                )
            ),
            "retention_correct": float(matrix[0, 0]),
            "retention_misclassified_as_churn": float(matrix[0, 1]),
            "churn_misclassified_as_retained": float(matrix[1, 0]),
            "churn_correct": float(matrix[1, 1]),
        }

    def _evaluate_thresholds(
        self,
        model: Any,
        X_test: pd.DataFrame,
        y_test: pd.Series,
    ) -> dict[str, float]:
        probabilities = model.predict_proba(X_test)
        classes = list(model.classes_)
        retention_index = classes.index(0)

        retention_probabilities = probabilities[:, retention_index]
        actual_retention = (y_test == 0).astype(int)

        metrics: dict[str, float] = {}

        for threshold in self.THRESHOLDS:
            predicted_retention = (retention_probabilities >= threshold).astype(int)

            prefix = f"threshold_{threshold:g}"

            metrics[f"{prefix}_precision"] = float(
                precision_score(
                    actual_retention,
                    predicted_retention,
                    zero_division=0,
                )
            )
            metrics[f"{prefix}_recall"] = float(
                recall_score(
                    actual_retention,
                    predicted_retention,
                    zero_division=0,
                )
            )
            metrics[f"{prefix}_f1"] = float(
                f1_score(
                    actual_retention,
                    predicted_retention,
                    zero_division=0,
                )
            )
            metrics[f"{prefix}_predicted_retained"] = float(predicted_retention.sum())
            metrics[f"{prefix}_false_positives"] = float(
                ((predicted_retention == 1) & (actual_retention == 0)).sum()
            )
            metrics[f"{prefix}_true_positives"] = float(
                ((predicted_retention == 1) & (actual_retention == 1)).sum()
            )

        return metrics

    def train(self, data: pd.DataFrame) -> dict[str, float]:
        X = data[self.FEATURES]
        y = data["churn"]

        if y.isna().any() or set(y.unique()) != {0, 1}:
            raise ValueError("Training data must contain both classes: 0 and 1.")

        if y.value_counts().min() < 2:
            raise ValueError(
                "Each class must contain at least two samples for stratified splitting."
            )

        test_size = max(0.2, y.nunique() / len(y))

        X_train, X_test, y_train, y_test = train_test_split(
            X,
            y,
            test_size=test_size,
            random_state=42,
            stratify=y,
        )

        baseline = DummyClassifier(strategy="most_frequent")
        baseline.fit(X_train, y_train)

        unweighted_model = self._build_model()
        unweighted_model.fit(X_train, y_train)

        balanced_model = self._build_model(class_weight="balanced")
        balanced_model.fit(X_train, y_train)

        models = {
            "dummy": baseline,
            "unweighted": unweighted_model,
            "balanced": balanced_model,
        }

        metrics: dict[str, float] = {}

        for model_name, model in models.items():
            model_metrics = self._evaluate(model, X_test, y_test)

            metrics.update(
                {
                    f"{model_name}_{metric_name}": value
                    for metric_name, value in model_metrics.items()
                }
            )

        metrics.update(
            self._evaluate_thresholds(
                unweighted_model,
                X_test,
                y_test,
            )
        )

        self.model_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        # Keep the balanced model as the provisional inference candidate.
        joblib.dump(balanced_model, self.model_path)

        return metrics

    def load(self) -> Any:
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model file not found: {self.model_path}")

        return joblib.load(self.model_path)

    def predict(self, data: pd.DataFrame) -> pd.DataFrame:
        model = self.load()

        X = data[self.FEATURES]

        predictions = model.predict(X)
        probabilities = model.predict_proba(X)

        classes = list(model.classes_)
        churn_index = classes.index(1)

        result = data[["customer_unique_id"]].copy()

        result["churn_probability"] = probabilities[:, churn_index]
        result["churn_prediction"] = predictions

        return result
