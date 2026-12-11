from dashboard.utils.cluster_profiles import (
    build_profile_table,
    describe_cluster,
    get_numeric_value,
)


def test_get_numeric_value_returns_float() -> None:
    result = get_numeric_value({"customer_count": 100}, "customer_count")

    assert result == 100.0


def test_get_numeric_value_rejects_non_numeric_value() -> None:
    import pytest

    with pytest.raises(ValueError, match="Expected a numeric value"):
        get_numeric_value({"customer_count": "invalid"}, "customer_count")


def test_describe_cluster_returns_behavioral_profile() -> None:
    cluster = {
        "avg_recency": 50,
        "avg_frequency": 2.5,
        "avg_monetary": 300.0,
    }

    baselines = {
        "avg_recency": 100.0,
        "avg_frequency": 1.5,
        "avg_monetary": 200.0,
    }

    label, description = describe_cluster(cluster, baselines)

    assert label == "Recent · High Value · Recurring"
    assert "50 days" in description
    assert "2.50 orders" in description
    assert "R$ 300.00" in description


def test_build_profile_table_formats_metrics() -> None:
    profiles = [
        {
            "rfm_segment": "At Risk High Value",
            "cluster_id": 0,
            "customer_count": 100,
            "segment_percentage": 80.0,
            "cluster_percentage": 25.0,
            "avg_recency": 120.5,
            "median_recency": 110.0,
            "avg_frequency": 1.5,
            "avg_monetary": 300.0,
            "median_monetary": 250.0,
            "total_revenue": 30000.0,
            "revenue_share": 20.0,
            "repeat_customer_percentage": 40.0,
        }
    ]

    result = build_profile_table(profiles)

    assert len(result) == 1
    assert result[0]["RFM Segment"] == "At Risk High Value"
    assert result[0]["Cluster"] == "Cluster 0"
    assert result[0]["Customers"] == "100"
    assert result[0]["% of RFM Segment"] == "80.00%"
    assert result[0]["% of Cluster"] == "25.00%"
    assert result[0]["Avg. Recency (days)"] == "120.5"
    assert result[0]["Avg. Frequency"] == "1.50"
    assert "R$" in result[0]["Revenue"]
    assert result[0]["Repeat Customers"] == "40.00%"
