from pathlib import Path

from prefect import task

from pipelines.ingestion.downloader import DatasetDownloader
from pipelines.ingestion.manager import DatasetManager
from pipelines.quality.runner import DataQualityRunner
from pipelines.warehouse.database_config import Database
from pipelines.warehouse.loader import RawLoader

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIRECTORY = PROJECT_ROOT / "data" / "external" / "olist" / "raw"
DATABASE_PATH = PROJECT_ROOT / "data" / "warehouse" / "customer_intelligence.duckdb"


@task(name="download-dataset", retries=2, retry_delay_seconds=30)
def download_dataset() -> None:
    manager = DatasetManager()
    dataset = manager.get("olist")
    workspace = manager.workspace(dataset.name)

    with DatasetDownloader() as downloader:
        downloader.download(dataset, workspace)


@task(name="load-raw-data")
def load_raw_data() -> None:
    database = Database(DATABASE_PATH)
    loader = RawLoader(database, RAW_DIRECTORY)
    loader.load_all()


@task(name="run-raw-quality-checks")
def run_raw_quality_checks() -> None:
    database = Database(DATABASE_PATH)
    report = DataQualityRunner(database).run_raw_checks()

    if not report.passed:
        failures = [result.name for result in report.results if not result.passed]
        raise RuntimeError(f"Raw data quality checks failed: {', '.join(failures)}")


@task(name="build-python-analytics")
def build_python_analytics() -> None:
    from scripts.build_analytics import main

    main()


@task(name="run-analytics-quality-checks")
def run_analytics_quality_checks() -> None:
    database = Database(DATABASE_PATH)
    report = DataQualityRunner(database).run_analytics_checks()

    if not report.passed:
        failures = [result.name for result in report.results if not result.passed]
        raise RuntimeError(f"Analytics quality checks failed: {', '.join(failures)}")
