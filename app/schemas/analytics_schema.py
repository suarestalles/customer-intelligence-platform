from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class CustomerSegmentResponse(BaseModel):
    segment: str
    customers: int
    average_spending: float
    average_frequency: float
    average_recency: float


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: str
    total_orders: int
    total_items: int
    total_spent: float
    average_order_value: float
    first_order_date: datetime | None
    last_order_date: datetime | None
    customer_lifetime_days: int | None


class CustomerRFMResponse(BaseModel):
    customer_id: str
    recency: int
    frequency: int
    monetary: float
    recency_score: int
    frequency_score: int
    monetary_score: int
    rfm_score: int
    segment: str


class KPIResponse(BaseModel):
    total_customers: int = Field(description="Total de customers in the analytics customer base.")
    total_orders: int = Field(description="Total of delivered orders.")
    total_revenue: float = Field(
        description="Total historical customer spending from delivered orders."
    )
    average_order_value: float = Field(
        description="Average payment value per delivered order (total revenue / total orders)."
    )


class MonthlyRevenueResponse(BaseModel):
    month: date = Field(description="Calendar month of the delivered orders.")
    revenue: float = Field(description="Total payment value from delivered orders in the month.")
    orders: int = Field(description="Number of delivered orders in the month.")
    average_order_value: float = Field(
        description="Average payment value per delivered order in the month."
    )


class RevenueResponse(BaseModel):
    total_revenue: float = Field(description="Total payment value from delivered orders.")
    total_orders: int = Field(description="Total number of delivered orders.")
    average_order_value: float = Field(description="Average payment value per delivered order.")
    monthly: list[MonthlyRevenueResponse]


class ProductAnalyticsResponse(BaseModel):
    product_id: str = Field(description="Unique product identifier.")
    product_category: str | None = Field(description="Product category from the product catalog.")
    total_items: int = Field(description="Total units sold in delivered orders.")
    total_orders: int = Field(
        description="Number of distinct delivered orders containing the product."
    )
    total_revenue: float = Field(
        description="Gross item value (sum of order item prices), excluding freight."
    )
    total_freight: float = Field(
        description="Total freight value associated with the product's delivered items."
    )
    average_item_price: float = Field(description="Average item price, excluding freight.")


class ProductAnalyticsListResponse(BaseModel):
    total_products: int = Field(description="Number of distinct products matching the filters.")
    total_items: int = Field(
        description="Total units sold by matching products in delivered orders."
    )
    total_revenue: float = Field(description="Gross item value, excluding freight.")
    products: list[ProductAnalyticsResponse]


class CategoryAnalyticsResponse(BaseModel):
    category: str | None = Field(description="Product category name.")
    total_items: int = Field(description="Total units sold in delivered orders.")
    total_orders: int = Field(
        description="Number of distinct delivered orders containing this category."
    )
    total_revenue: float = Field(description="Gross item value, excluding freight.")
    total_freight: float = Field(description="Total freight value associated with the category.")


class CategoryAnalyticsListResponse(BaseModel):
    total_categories: int = Field(description="Number of distinct non-null product categories.")
    categories: list[CategoryAnalyticsResponse]


class CustomerSummaryResponse(BaseModel):
    total_customers: int = Field(
        description="""
            Total customers in the analytics customer base,
            including those without delivered orders."
        """
    )
    total_revenue: float = Field(description="Total historical spending from delivered orders.")
    average_spend: float = Field(
        description="""
        Average historical spending per customer in the entire customer base,
        including zero-spend customers.
        """
    )
    average_orders: float = Field(
        description="Average number of delivered orders per customer in the entire customer base."
    )


class CustomerCohortResponse(BaseModel):
    cohort_month: date
    months_since_first_purchase: int
    customers: int
    retained_customers: int
    retention_rate: float


class ClusterModelMetadataResponse(BaseModel):
    model_name: str
    model_version: str
    model_alias: str
    model_run_id: str
    inference_timestamp: datetime
    batch_id: str
    source_table: str


class ClusterDistributionResponse(BaseModel):
    cluster_id: int
    customer_count: int
    percentage: float

    avg_recency: float
    median_recency: float
    avg_frequency: float
    avg_monetary: float
    median_monetary: float

    total_revenue: float
    revenue_share: float
    repeat_customer_percentage: float


class ClusterListResponse(BaseModel):
    total_customers: int
    clusters: list[ClusterDistributionResponse]
    model: ClusterModelMetadataResponse


class CustomerClusterResponse(BaseModel):
    customer_id: str
    cluster_id: int
    model_version: str
    model_alias: str
    inference_timestamp: datetime


class ClusterCustomerResponse(BaseModel):
    customer_id: str
    cluster_id: int
    total_orders: int
    total_spent: float
    recency: int
    frequency: int
    monetary: float


class ClusterCustomerListResponse(BaseModel):
    cluster_id: int
    total_customers: int
    customers: list[ClusterCustomerResponse]


class RFMClusterComparisonCellResponse(BaseModel):
    rfm_segment: str
    cluster_id: int
    customer_count: int
    segment_percentage: float
    cluster_percentage: float


class RFMClusterComparisonResponse(BaseModel):
    total_customers: int
    cells: list[RFMClusterComparisonCellResponse]


class RFMClusterProfileCellResponse(BaseModel):
    rfm_segment: str
    cluster_id: int
    customer_count: int

    segment_percentage: float
    cluster_percentage: float

    avg_recency: float
    median_recency: float
    avg_frequency: float
    avg_monetary: float
    median_monetary: float

    total_revenue: float
    revenue_share: float
    repeat_customer_percentage: float


class RFMClusterProfilesResponse(BaseModel):
    total_customers: int
    cells: list[RFMClusterProfileCellResponse]
