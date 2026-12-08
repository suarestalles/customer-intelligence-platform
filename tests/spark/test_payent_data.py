from pipelines.spark.payment_data import load_payments
from pipelines.spark.session import create_spark_session


def test_load_payments() -> None:
    spark = create_spark_session(
        app_name="OlistPaymentsTest",
        master="local[2]",
    )

    try:
        payments = load_payments(spark)

        assert payments.count() == 103886
        assert len(payments.columns) == 5

        assert payments.schema["payment_sequential"].dataType.simpleString() == "int"
        assert payments.schema["payment_value"].dataType.simpleString() == "double"

    finally:
        spark.stop()
