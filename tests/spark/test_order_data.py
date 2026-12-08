from pipelines.spark.order_data import load_orders
from pipelines.spark.session import create_spark_session


def test_load_orders() -> None:
    spark = create_spark_session(
        app_name="OlistOrdersTest",
        master="local[2]",
    )

    try:
        orders = load_orders(spark)

        assert orders.count() == 99441
        assert len(orders.columns) == 8

        assert orders.schema["order_purchase_timestamp"].dataType.simpleString() == "timestamp"
        assert orders.schema["order_status"].dataType.simpleString() == "string"

    finally:
        spark.stop()
