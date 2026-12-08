import subprocess
from pathlib import Path
from time import perf_counter

from prefect import flow, get_run_logger, task

from pipelines.orchestration.tasks import (
    build_python_analytics,
    download_dataset,
    load_raw_data,
    run_analytics_quality_checks,
    run_raw_quality_checks,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@task(name="run-dbt-models")
def run_dbt_models() -> None:
    logger = get_run_logger()

    commands = [
        ["uv", "run", "dbt", "run", "--project-dir", "dbt"],
        ["uv", "run", "dbt", "test", "--project-dir", "dbt"],
    ]

    for command in commands:
        logger.info("Executing: %s", " ".join(command))

        result = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        if result.stdout:
            logger.info("%s", result.stdout)

        if result.stderr:
            logger.warning("%s", result.stderr)

        if result.returncode != 0:
            raise RuntimeError(
                f"Command failed with exit code {result.returncode}: {' '.join(command)}"
            )


@flow(
    name="customer-intelligence-pipeline",
    log_prints=True,
)
def customer_intelligence_pipeline() -> dict[str, object]:
    logger = get_run_logger()
    start_time = perf_counter()

    steps_completed = 0

    try:
        logger.info("Starting Customer Intelligence Pipeline.")

        download_dataset()
        steps_completed += 1

        load_raw_data()
        steps_completed += 1

        run_raw_quality_checks()
        steps_completed += 1

        build_python_analytics()
        steps_completed += 1

        run_dbt_models()
        steps_completed += 1

        run_analytics_quality_checks()
        steps_completed += 1

        duration = round(perf_counter() - start_time, 2)

        report: dict[str, object] = {
            "status": "completed",
            "steps_completed": steps_completed,
            "duration_seconds": duration,
        }

        logger.info("Pipeline completed successfully: %s", report)

        return report

    except Exception as exc:
        logger.error(
            "Pipeline failed after %s completed steps: %s",
            steps_completed,
            exc,
        )
        raise

    finally:
        duration = round(perf_counter() - start_time, 2)
        logger.info("Pipeline execution duration: %.2f seconds", duration)
