"""Acceptance criteria for the customer clustering model."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ClusteringValidationThresholds:
    min_silhouette: float = 0.30
    max_davies_bouldin: float = 1.00
    min_cluster_pct: float = 1.00
    min_stability_ari: float = 0.90
    expected_clusters: int = 4


def evaluate_clustering_candidate(
    *,
    silhouette: float,
    davies_bouldin: float,
    cluster_sizes: list[int],
    initialization_stability_ari: float,
    sample_stability_ari: float,
    thresholds: ClusteringValidationThresholds | None = None,
) -> dict[str, object]:
    """Evaluate whether a clustering candidate meets project criteria."""
    policy = thresholds or ClusteringValidationThresholds()

    if not cluster_sizes or any(size <= 0 for size in cluster_sizes):
        raise ValueError("Cluster sizes must contain positive values.")

    if len(cluster_sizes) != policy.expected_clusters:
        raise ValueError(
            f"Expected {policy.expected_clusters} clusters, received {len(cluster_sizes)}."
        )

    total_customers = sum(cluster_sizes)
    min_cluster_pct = min(cluster_sizes) / total_customers * 100

    checks = {
        "silhouette": silhouette >= policy.min_silhouette,
        "davies_bouldin": davies_bouldin <= policy.max_davies_bouldin,
        "minimum_cluster_size": min_cluster_pct >= policy.min_cluster_pct,
        "initialization_stability": (initialization_stability_ari >= policy.min_stability_ari),
        "sample_stability": sample_stability_ari >= policy.min_stability_ari,
    }

    return {
        "accepted": all(checks.values()),
        "checks": checks,
        "minimum_cluster_pct": min_cluster_pct,
        "customer_count": total_customers,
    }
