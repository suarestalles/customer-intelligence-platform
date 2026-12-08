from pipelines.spark.product_data import load_products
from pipelines.spark.session import create_spark_session


def test_load_products() -> None:
    spark = create_spark_session(
        app_name="OlistProductsTest",
        master="local[2]",
    )

    try:
        products = load_products(spark)

        assert products.count() == 32951
        assert len(products.columns) == 9

        assert products.schema["product_id"].dataType.simpleString() == "string"
        assert products.schema["product_weight_g"].dataType.simpleString() == "int"
        assert products.schema["product_photos_qty"].dataType.simpleString() == "int"

    finally:
        spark.stop()
