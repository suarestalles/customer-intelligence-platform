from fastapi import HTTPException, status

from app.repositories.analytics_repo import AnalyticsRepository
from app.schemas.analytics_schema import (
    CategoryAnalyticsListResponse,
    CategoryAnalyticsResponse,
    ClusterCustomerListResponse,
    ClusterCustomerResponse,
    ClusterDistributionResponse,
    ClusterListResponse,
    ClusterModelMetadataResponse,
    CustomerClusterResponse,
    CustomerCohortResponse,
    CustomerResponse,
    CustomerRFMResponse,
    CustomerSegmentResponse,
    CustomerSummaryResponse,
    KPIResponse,
    MonthlyRevenueResponse,
    ProductAnalyticsListResponse,
    ProductAnalyticsResponse,
    RevenueResponse,
    RFMClusterComparisonCellResponse,
    RFMClusterComparisonResponse,
    RFMClusterProfileCellResponse,
    RFMClusterProfilesResponse,
)


class AnalyticsService:
    def __init__(self, repository: AnalyticsRepository) -> None:
        self.repository = repository

    def get_segments(self) -> list[CustomerSegmentResponse]:
        rows = self.repository.get_segments()

        return [
            CustomerSegmentResponse(
                segment=row[0],
                customers=row[1],
                average_spending=float(row[2]),
                average_frequency=float(row[3]),
                average_recency=float(row[4]),
            )
            for row in rows
        ]

    def get_customers(
        self,
        segment: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[CustomerResponse]:
        rows = self.repository.get_customers(segment, limit, offset)

        return [
            CustomerResponse(
                customer_id=row[0],
                total_orders=row[1],
                total_items=row[2],
                total_spent=float(row[3]),
                average_order_value=float(row[4]),
                first_order_date=row[5],
                last_order_date=row[6],
                customer_lifetime_days=row[7],
            )
            for row in rows
        ]

    def get_customer(self, customer_id: str) -> tuple[CustomerResponse, CustomerRFMResponse]:
        row = self.repository.get_customer(customer_id)

        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found!")
        customer = CustomerResponse(
            customer_id=row[0],
            total_orders=row[1],
            total_items=row[2],
            total_spent=float(row[3]),
            average_order_value=float(row[4]),
            first_order_date=row[5],
            last_order_date=row[6],
            customer_lifetime_days=row[7],
        )

        rfm = CustomerRFMResponse(
            customer_id=row[0],
            recency=row[8],
            frequency=row[9],
            monetary=float(row[10]),
            recency_score=row[11],
            frequency_score=row[12],
            monetary_score=row[13],
            rfm_score=row[14],
            segment=row[15],
        )

        return customer, rfm

    def get_kpis(self) -> KPIResponse:
        row = self.repository.get_kpis()

        return KPIResponse(
            total_customers=row[0],
            total_orders=row[1],
            total_revenue=float(row[2]),
            average_order_value=float(row[3]),
        )

    def get_revenue(self) -> RevenueResponse:
        total = self.repository.get_revenue()
        monthly = self.repository.get_monthly_revenue()

        return RevenueResponse(
            total_revenue=float(total[0]),
            total_orders=int(total[1]),
            average_order_value=float(total[2]),
            monthly=[
                MonthlyRevenueResponse(
                    month=row[0].date() if hasattr(row[0], "date") else row[0],
                    revenue=float(row[1]),
                    orders=int(row[2]),
                    average_order_value=float(row[3]),
                )
                for row in monthly
            ],
        )

    def get_products(
        self,
        category: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> ProductAnalyticsListResponse:
        summary, rows = self.repository.get_products(
            category,
            limit,
            offset,
        )

        products = [
            ProductAnalyticsResponse(
                product_id=row[0],
                product_category=row[1],
                total_items=int(row[2]),
                total_orders=int(row[3]),
                total_revenue=float(row[4]),
                total_freight=float(row[5]),
                average_item_price=float(row[6]),
            )
            for row in rows
        ]

        return ProductAnalyticsListResponse(
            total_products=int(summary[0]),
            total_items=int(summary[1]),
            total_revenue=float(summary[2]),
            products=products,
        )

    def get_product_categories(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> CategoryAnalyticsListResponse:
        summary, rows = self.repository.get_product_categories(limit, offset)

        categories = [
            CategoryAnalyticsResponse(
                category=row[0],
                total_items=int(row[1]),
                total_orders=int(row[2]),
                total_revenue=float(row[3]),
                total_freight=float(row[4]),
            )
            for row in rows
        ]

        return CategoryAnalyticsListResponse(
            total_categories=int(summary[0]),
            categories=categories,
        )

    def get_customer_summary(self) -> CustomerSummaryResponse:
        row = self.repository.get_customer_summary()

        return CustomerSummaryResponse(
            total_customers=int(row[0]),
            total_revenue=float(row[1]),
            average_spend=float(row[2]),
            average_orders=float(row[3]),
        )

    def get_customer_cohorts(
        self,
    ) -> list[CustomerCohortResponse]:
        rows = self.repository.get_customer_cohorts()

        return [
            CustomerCohortResponse(
                cohort_month=row[0],
                months_since_first_purchase=row[1],
                customers=row[2],
                retained_customers=row[3],
                retention_rate=float(row[4]),
            )
            for row in rows
        ]

    def get_clusters(self) -> ClusterListResponse:
        rows = self.repository.get_cluster_distribution()

        if not rows:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Customer clusters have not been generated.",
            )

        metadata = self.repository.get_cluster_model_metadata()

        if metadata is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Customer cluster model metadata is unavailable.",
            )

        profile_rows = self.repository.get_cluster_profiles()

        profiles_by_cluster = {int(row[0]): row for row in profile_rows}

        clusters = []

        for row in rows:
            cluster_id = int(row[0])

            profile = profiles_by_cluster.get(cluster_id)

            if profile is None:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Profile data unavailable for cluster {cluster_id}.",
                )

            clusters.append(
                ClusterDistributionResponse(
                    cluster_id=cluster_id,
                    customer_count=int(row[1]),
                    percentage=float(row[2]),
                    avg_recency=float(profile[2]),
                    median_recency=float(profile[3]),
                    avg_frequency=float(profile[4]),
                    avg_monetary=float(profile[5]),
                    median_monetary=float(profile[6]),
                    total_revenue=float(profile[7]),
                    revenue_share=float(profile[8]),
                    repeat_customer_percentage=float(profile[9]),
                )
            )

        model = ClusterModelMetadataResponse(
            model_name=str(metadata[0]),
            model_version=str(metadata[1]),
            model_alias=str(metadata[2]),
            model_run_id=str(metadata[3]),
            inference_timestamp=metadata[4],
            batch_id=str(metadata[5]),
            source_table=str(metadata[6]),
        )

        return ClusterListResponse(
            total_customers=sum(cluster.customer_count for cluster in clusters),
            clusters=clusters,
            model=model,
        )

    def get_customer_cluster(
        self,
        customer_id: str,
    ) -> CustomerClusterResponse:
        row = self.repository.get_customer_cluster(customer_id)

        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Customer cluster not found.",
            )

        return CustomerClusterResponse(
            customer_id=str(row[0]),
            cluster_id=int(row[1]),
            model_version=str(row[2]),
            model_alias=str(row[3]),
            inference_timestamp=row[4],
        )

    def get_cluster_customers(
        self,
        cluster_id: int,
        limit: int = 50,
        offset: int = 0,
    ) -> ClusterCustomerListResponse:
        total_customers, rows = self.repository.get_cluster_customers(
            cluster_id,
            limit,
            offset,
        )

        customers = [
            ClusterCustomerResponse(
                customer_id=str(row[0]),
                cluster_id=int(row[1]),
                total_orders=int(row[2]),
                total_spent=float(row[3]),
                recency=int(row[4]),
                frequency=int(row[5]),
                monetary=float(row[6]),
            )
            for row in rows
        ]

        return ClusterCustomerListResponse(
            cluster_id=cluster_id,
            total_customers=total_customers,
            customers=customers,
        )

    def get_rfm_cluster_comparison(
        self,
    ) -> RFMClusterComparisonResponse:
        rows = self.repository.get_rfm_cluster_comparison()

        if not rows:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RFM and clustering data are not available.",
            )

        cells = [
            RFMClusterComparisonCellResponse(
                rfm_segment=row[0],
                cluster_id=int(row[1]),
                customer_count=int(row[2]),
                segment_percentage=float(row[3]),
                cluster_percentage=float(row[4]),
            )
            for row in rows
        ]

        return RFMClusterComparisonResponse(
            total_customers=sum(cell.customer_count for cell in cells),
            cells=cells,
        )

    def get_rfm_cluster_profiles(self) -> RFMClusterProfilesResponse:
        rows = self.repository.get_rfm_cluster_profiles()

        if not rows:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RFM and cluster profile data is not available",
            )

        cells = [
            RFMClusterProfileCellResponse(
                rfm_segment=row[0],
                cluster_id=row[1],
                customer_count=row[2],
                segment_percentage=row[3],
                cluster_percentage=row[4],
                avg_recency=row[5],
                median_recency=row[6],
                avg_frequency=row[7],
                avg_monetary=row[8],
                median_monetary=row[9],
                total_revenue=row[10],
                revenue_share=row[11],
                repeat_customer_percentage=row[12],
            )
            for row in rows
        ]

        return RFMClusterProfilesResponse(
            total_customers=sum(cell.customer_count for cell in cells),
            cells=cells,
        )
