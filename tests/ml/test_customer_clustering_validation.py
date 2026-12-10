import pytest

from pipelines.ml.customer_clustering_validation import (
    evaluate_clustering_candidate,
)


def test_candidate_should_pass_all_acceptance_criteria():
    result = evaluate_clustering_candidate(
        silhouette=0.3709,
        davies_bouldin=0.786,
        cluster_sizes=[27733, 2801, 35970, 26854],
        initialization_stability_ari=0.9803,
        sample_stability_ari=0.9905,
    )

    assert result["accepted"] is True
    assert all(result["checks"].values())


def test_candidate_should_fail_low_silhouette():
    result = evaluate_clustering_candidate(
        silhouette=0.20,
        davies_bouldin=0.786,
        cluster_sizes=[27733, 2801, 35970, 26854],
        initialization_stability_ari=0.9803,
        sample_stability_ari=0.9905,
    )

    assert result["accepted"] is False
    assert result["checks"]["silhouette"] is False


def test_candidate_should_fail_small_cluster():
    result = evaluate_clustering_candidate(
        silhouette=0.3709,
        davies_bouldin=0.786,
        cluster_sizes=[50000, 30000, 13000, 368],
        initialization_stability_ari=0.9803,
        sample_stability_ari=0.9905,
    )

    assert result["accepted"] is False
    assert result["checks"]["minimum_cluster_size"] is False


def test_candidate_should_fail_low_stability():
    result = evaluate_clustering_candidate(
        silhouette=0.3709,
        davies_bouldin=0.786,
        cluster_sizes=[27733, 2801, 35970, 26854],
        initialization_stability_ari=0.85,
        sample_stability_ari=0.9905,
    )

    assert result["accepted"] is False
    assert result["checks"]["initialization_stability"] is False


def test_candidate_should_reject_unexpected_cluster_count():
    with pytest.raises(ValueError, match="Expected 4 clusters"):
        evaluate_clustering_candidate(
            silhouette=0.3709,
            davies_bouldin=0.786,
            cluster_sizes=[50000, 30000, 13358],
            initialization_stability_ari=0.9803,
            sample_stability_ari=0.9905,
        )
