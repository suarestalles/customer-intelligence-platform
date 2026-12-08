from pipelines.spark.customer_data import load_customers
from pipelines.spark.session import create_spark_session


def test_load_customers() -> None:
    spark = create_spark_session(
        app_name="OlistCustomersTest",
        master="local[2]",
    )

    try:
        customers = load_customers(spark)

        assert customers.count() == 99441
        assert len(customers.columns) == 5

        expected_columns = [
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ]

        assert customers.columns == expected_columns

    finally:
        spark.stop()
