from collections.abc import Callable

import pytest

from pipelines.orchestration import flows


def test_customer_intelligence_pipeline_completes_successfully(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    executed_steps: list[str] = []

    def record_step(name: str) -> Callable[[], None]:
        def execute() -> None:
            executed_steps.append(name)

        return execute

    monkeypatch.setattr(
        flows,
        "download_dataset",
        record_step("download_dataset"),
    )
    monkeypatch.setattr(
        flows,
        "load_raw_data",
        record_step("load_raw_data"),
    )
    monkeypatch.setattr(
        flows,
        "run_raw_quality_checks",
        record_step("run_raw_quality_checks"),
    )
    monkeypatch.setattr(
        flows,
        "build_python_analytics",
        record_step("build_python_analytics"),
    )
    monkeypatch.setattr(
        flows,
        "run_dbt_models",
        record_step("run_dbt_models"),
    )
    monkeypatch.setattr(
        flows,
        "run_analytics_quality_checks",
        record_step("run_analytics_quality_checks"),
    )

    report = flows.customer_intelligence_pipeline()

    assert report["status"] == "completed"
    assert report["steps_completed"] == 6
    assert isinstance(report["duration_seconds"], float)
    assert report["duration_seconds"] >= 0

    assert executed_steps == [
        "download_dataset",
        "load_raw_data",
        "run_raw_quality_checks",
        "build_python_analytics",
        "run_dbt_models",
        "run_analytics_quality_checks",
    ]


def test_customer_intelligence_pipeline_stops_on_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    executed_steps: list[str] = []

    def record_step(name: str) -> Callable[[], None]:
        def execute() -> None:
            executed_steps.append(name)

        return execute

    def fail_raw_quality_checks() -> None:
        executed_steps.append("run_raw_quality_checks")
        raise RuntimeError("Raw quality checks failed")

    monkeypatch.setattr(
        flows,
        "download_dataset",
        record_step("download_dataset"),
    )
    monkeypatch.setattr(
        flows,
        "load_raw_data",
        record_step("load_raw_data"),
    )
    monkeypatch.setattr(
        flows,
        "run_raw_quality_checks",
        fail_raw_quality_checks,
    )
    monkeypatch.setattr(
        flows,
        "build_python_analytics",
        record_step("build_python_analytics"),
    )
    monkeypatch.setattr(
        flows,
        "run_dbt_models",
        record_step("run_dbt_models"),
    )
    monkeypatch.setattr(
        flows,
        "run_analytics_quality_checks",
        record_step("run_analytics_quality_checks"),
    )

    with pytest.raises(RuntimeError, match="Raw quality checks failed"):
        flows.customer_intelligence_pipeline()

    assert executed_steps == [
        "download_dataset",
        "load_raw_data",
        "run_raw_quality_checks",
    ]
