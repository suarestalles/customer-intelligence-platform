from dashboard.utils.formatters import (
    format_compact_currency,
    format_number,
)


def get_numeric_value(data: dict[str, object], key: str) -> float:
    value = data.get(key)

    if not isinstance(value, int | float):
        raise ValueError(f"Expected a numeric value for '{key}'.")

    return float(value)


def describe_cluster(
    cluster: dict[str, object],
    baselines: dict[str, float],
) -> tuple[str, str]:
    avg_recency = get_numeric_value(cluster, "avg_recency")
    avg_frequency = get_numeric_value(cluster, "avg_frequency")
    avg_monetary = get_numeric_value(cluster, "avg_monetary")

    recent = avg_recency < baselines["avg_recency"]
    frequent = avg_frequency > baselines["avg_frequency"]
    high_value = avg_monetary > baselines["avg_monetary"]

    characteristics = [
        "Recent" if recent else "Less Recent",
        "High Value" if high_value else "Lower Value",
        "Recurring" if frequent else "Mostly One-Time",
    ]

    label = " · ".join(characteristics)

    description = (
        f"Average recency: {avg_recency:.0f} days. "
        f"Average frequency: {avg_frequency:.2f} orders. "
        f"Average monetary value: R$ {avg_monetary:,.2f}. "
    )

    if recent:
        description += "These customers purchased more recently than the overall average. "
    else:
        description += "These customers have been inactive longer than the overall average. "

    if frequent:
        description += "They have a higher purchase frequency than the overall average. "
    else:
        description += "Most customers in this group have made only one purchase. "

    if high_value:
        description += "Their historical spending is above the overall average."
    else:
        description += "Their historical spending is below the overall average."

    return label, description


def format_percentage(value: object) -> str:
    if not isinstance(value, int | float):
        return "—"

    return f"{value:.2f}%"


def format_metric(value: object, decimals: int = 2) -> str:
    if not isinstance(value, int | float):
        return "—"

    return f"{value:,.{decimals}f}"


def build_profile_table(
    profiles: list[dict[str, object]],
) -> list[dict[str, str]]:
    return [
        {
            "RFM Segment": str(item["rfm_segment"]),
            "Cluster": f"Cluster {item['cluster_id']}",
            "Customers": format_number(int(get_numeric_value(item, "customer_count"))),
            "% of RFM Segment": format_percentage(item["segment_percentage"]),
            "% of Cluster": format_percentage(item["cluster_percentage"]),
            "Avg. Recency (days)": format_metric(item["avg_recency"], 1),
            "Median Recency (days)": format_metric(item["median_recency"], 1),
            "Avg. Frequency": format_metric(item["avg_frequency"]),
            "Avg. Monetary": format_compact_currency(get_numeric_value(item, "avg_monetary")),
            "Median Monetary": format_compact_currency(get_numeric_value(item, "median_monetary")),
            "Revenue": format_compact_currency(get_numeric_value(item, "total_revenue")),
            "Revenue Share": format_percentage(item["revenue_share"]),
            "Repeat Customers": format_percentage(item["repeat_customer_percentage"]),
        }
        for item in profiles
    ]
