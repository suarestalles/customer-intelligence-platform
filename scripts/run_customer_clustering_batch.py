"""Run the customer clustering batch inference flow."""

from pipelines.orchestration.customer_clustering_batch_flow import (
    customer_clustering_batch_flow,
)

if __name__ == "__main__":
    result = customer_clustering_batch_flow()
    print("Customer clustering batch result:")
    print(result)
