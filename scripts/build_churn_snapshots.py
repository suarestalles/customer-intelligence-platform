import os
from pathlib import Path

from pipelines.ml.churn_pipeline import ChurnPipeline
from pipelines.warehouse.database_config import Database


def main() -> None:
    database = Database(
        Path(os.getenv("DATABASE_PATH", "data/warehouse/customer_intelligence.duckdb"))
    )
    pipeline = ChurnPipeline(database)

    pipeline.build_temporal_dataset()

    print("Temporal churn snapshots built successfully.")


if __name__ == "__main__":
    main()
