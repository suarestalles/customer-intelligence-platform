from pipelines.spark.session import create_spark_session


def test_create_spark_session() -> None:
    spark = create_spark_session(
        app_name="CustomerIntelligencePlatformTest",
        master="local[2]",
    )

    try:
        assert spark.version == "4.3.0"
        assert spark.sparkContext.master == "local[2]"
        assert spark.sparkContext.appName == "CustomerIntelligencePlatformTest"
    finally:
        spark.stop()
