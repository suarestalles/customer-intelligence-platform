"""Run the customer clustering MLOps Prefect flow."""

from pipelines.orchestration.mlops_flow import (
    customer_clustering_mlops_flow,
)

if __name__ == "__main__":
    result = customer_clustering_mlops_flow()
    print("\nCustomer clustering MLOps result:")
    print(result)
