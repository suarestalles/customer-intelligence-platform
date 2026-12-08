from pipelines.spark.order_items_data import load_order_items
from pipelines.spark.session import create_spark_session


def test_load_order_items() -> None:
    spark = create_spark_session(
        app_name="OlistOrderItemsTest",
        master="local[2]",
    )

    try:
        items = load_order_items(spark)

        assert items.count() == 112650
        assert len(items.columns) == 7

        assert items.schema["order_id"].dataType.simpleString() == "string"
        assert items.schema["order_item_id"].dataType.simpleString() == "int"
        assert items.schema["price"].dataType.simpleString() == "double"

    finally:
        spark.stop()
