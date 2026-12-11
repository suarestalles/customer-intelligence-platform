from typing import Any, TypeGuard

import httpx2


class AnalyticsAPIClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def _get(self, endpoint: str) -> object:
        response = httpx2.get(f"{self.base_url}{endpoint}", timeout=10.0)
        response.raise_for_status()

        return response.json()

    @staticmethod
    def _is_dict(value: object) -> TypeGuard[dict[str, Any]]:
        return isinstance(value, dict)

    @staticmethod
    def _is_list_of_dicts(
        value: object,
    ) -> TypeGuard[list[dict[str, Any]]]:
        return isinstance(value, list) and all(isinstance(item, dict) for item in value)

    def _get_dict(self, endpoint: str) -> dict[str, Any]:
        response = self._get(endpoint)

        if not self._is_dict(response):
            raise ValueError(f"Expected a JSON object from {endpoint}")

        return response

    def _get_list_of_dicts(
        self,
        endpoint: str,
    ) -> list[dict[str, Any]]:
        response = self._get(endpoint)

        if not self._is_list_of_dicts(response):
            raise ValueError(f"Expected a JSON list from {endpoint}")

        return response

    def get_kpis(self) -> dict[str, Any]:
        return self._get_dict("/api/v1/analytics/kpis")

    def get_revenue(self) -> dict[str, Any]:
        return self._get_dict("/api/v1/analytics/revenue")

    def get_segments(self) -> list[dict[str, Any]]:
        return self._get_list_of_dicts("/api/v1/analytics/segments")

    def get_customers(
        self,
        segment: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        endpoint = f"/api/v1/analytics/customers?limit={limit}&offset={offset}"

        if segment:
            from urllib.parse import quote

            endpoint += f"&segment={quote(segment)}"

        return self._get_list_of_dicts(endpoint)

    def get_products(
        self,
        category: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        endpoint = f"/api/v1/analytics/products?limit={limit}&offset={offset}"

        if category:
            from urllib.parse import quote

            endpoint += f"&category={quote(category)}"

        return self._get_dict(endpoint)

    def get_product_categories(
        self,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._get_dict(
            f"/api/v1/analytics/products/categories?limit={limit}&offset={offset}"
        )

    def get_customer_summary(self) -> dict[str, Any]:
        return self._get_dict("/api/v1/analytics/customers/summary")

    def get_customer_cohorts(self) -> list[dict[str, Any]]:
        return self._get_list_of_dicts("/api/v1/analytics/cohorts")

    def get_clusters(self) -> dict[str, Any]:
        return self._get_dict("/api/v1/analytics/clusters")

    def get_customer_cluster(
        self,
        customer_id: str,
    ) -> dict[str, Any]:
        from urllib.parse import quote

        encoded_customer_id = quote(customer_id, safe="")

        return self._get_dict(f"/api/v1/analytics/customer/{encoded_customer_id}/cluster")

    def get_cluster_customers(
        self,
        cluster_id: int,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._get_dict(
            f"/api/v1/analytics/clusters/{cluster_id}/customers?limit={limit}&offset={offset}"
        )

    def get_rfm_cluster_comparison(self) -> dict[str, object]:
        response = self._get_dict("/api/v1/analytics/segmentation/comparison")

        cells = response.get("cells")

        if not isinstance(cells, list):
            raise ValueError("Invalid RFM cluster comparison response: cells must be a list.")

        if not all(isinstance(cell, dict) for cell in cells):
            raise ValueError("Invalid RFM cluster comparison response: invalid cell.")

        return response

    def get_rfm_cluster_profiles(self) -> dict[str, object]:
        return self._get_dict("/api/v1/analytics/segmentation/profiles")
