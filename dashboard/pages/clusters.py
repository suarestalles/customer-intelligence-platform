import math
import os

import altair as alt
import streamlit as st

from dashboard.api_client import AnalyticsAPIClient
from dashboard.utils.formatters import (
    format_compact_currency,
    format_datetime,
    format_number,
)

API_URL = os.getenv("ANALYTICS_API_URL", "http://localhost:8000")

client = AnalyticsAPIClient(API_URL)


def get_numeric_value(data: dict[str, object], key: str) -> float:
    value = data.get(key)

    if not isinstance(value, int | float):
        raise ValueError(f"Expected a numeric value for '{key}'.")

    return float(value)


def describe_cluster(cluster: dict[str, object], baselines: dict[str, float]) -> tuple[str, str]:
    avg_recency = get_numeric_value(cluster, "avg_recency")
    avg_frequency = get_numeric_value(cluster, "avg_frequency")
    avg_monetary = get_numeric_value(cluster, "avg_monetary")

    recent = avg_recency < baselines["avg_recency"]
    frequent = avg_frequency > baselines["avg_frequency"]
    high_value = avg_monetary > baselines["avg_monetary"]

    characteristics = []

    characteristics.append("Recent" if recent else "Less Recent")
    characteristics.append("High Value" if high_value else "Lower Value")
    characteristics.append("Recurring" if frequent else "Mostly One-Time")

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


comparison = client.get_rfm_cluster_comparison()
comparison_cells = comparison["cells"]

if not isinstance(comparison_cells, list):
    st.error("Invalid RFM cluster comparison data.")
    st.stop()


st.set_page_config(
    page_title="Customer Clustering",
    page_icon="🔎",
    layout="wide",
)

# -------------------------------------------------------------------
# Session state and callbacks
# -------------------------------------------------------------------


def reset_page() -> None:
    st.session_state["cluster_page"] = 1


def change_page(delta: int) -> None:
    current_page = st.session_state.get("cluster_page", 1)
    total_pages = st.session_state.get("cluster_total_pages", 1)

    st.session_state["cluster_page"] = max(
        1,
        min(current_page + delta, total_pages),
    )


if "cluster_page" not in st.session_state:
    st.session_state["cluster_page"] = 1

# -------------------------------------------------------------------
# Header
# -------------------------------------------------------------------

st.title("Customer Clustering")
st.caption("Explore customer groups identified by the K-Means clustering model.")

# -------------------------------------------------------------------
# Load clustering information
# -------------------------------------------------------------------

try:
    cluster_data = client.get_clusters()

except Exception as exc:
    st.error("Unable to load customer clustering data.")
    st.exception(exc)
    st.stop()

clusters = cluster_data["clusters"]

if not clusters:
    st.info("No clustering data available.")
    st.stop()

total_customers = sum(int(cluster["customer_count"]) for cluster in clusters)

baselines = {
    "avg_recency": sum(
        float(cluster["avg_recency"]) * int(cluster["customer_count"]) for cluster in clusters
    )
    / total_customers,
    "avg_frequency": sum(
        float(cluster["avg_frequency"]) * int(cluster["customer_count"]) for cluster in clusters
    )
    / total_customers,
    "avg_monetary": sum(
        float(cluster["avg_monetary"]) * int(cluster["customer_count"]) for cluster in clusters
    )
    / total_customers,
}

model = cluster_data["model"]
total_customers = cluster_data["total_customers"]

model = cluster_data["model"]
total_customers = cluster_data["total_customers"]

if not clusters:
    st.info("No clustering data available.")
    st.stop()

# -------------------------------------------------------------------
# Distribution
# -------------------------------------------------------------------

st.subheader("Cluster Distribution")

chart_col, summary_col = st.columns([4, 1])

with chart_col:
    chart_data = {
        "cluster": [f"Cluster {item['cluster_id']}" for item in clusters],
        "customer_count": [item["customer_count"] for item in clusters],
        "percentage": [item["percentage"] for item in clusters],
    }

    donut_spec = {
        "mark": {
            "type": "arc",
            "innerRadius": 75,
            "outerRadius": 150,
        },
        "encoding": {
            "theta": {
                "field": "customer_count",
                "type": "quantitative",
                "stack": True,
            },
            "color": {
                "field": "cluster",
                "type": "nominal",
                "scale": {"scheme": "tableau10"},
                "legend": {
                    "title": "Cluster",
                    "orient": "bottom",
                },
            },
            "tooltip": [
                {
                    "field": "cluster",
                    "type": "nominal",
                    "title": "Cluster",
                },
                {
                    "field": "customer_count",
                    "type": "quantitative",
                    "title": "Customers",
                    "format": ",",
                },
                {
                    "field": "percentage",
                    "type": "quantitative",
                    "title": "Share",
                    "format": ".2f",
                },
            ],
        },
        "view": {"stroke": None},
        "height": 400,
    }

    st.vega_lite_chart(
        chart_data,
        donut_spec,
        width="stretch",
    )

    st.subheader("Cluster profiles")

    profile_columns = st.columns(2)

    for index, cluster in enumerate(clusters):
        label, description = describe_cluster(cluster, baselines)

        with profile_columns[index % 2]:
            with st.container(border=True):
                st.markdown(f"**Cluster {cluster['cluster_id']} — {label}**")

                st.caption(
                    f"{cluster['customer_count']:,} customers "
                    f"({cluster['percentage']:.2f}% of the base)"
                )

                st.write(description)

                metric_col1, metric_col2 = st.columns(2)

                metric_col1.metric(
                    "Revenue share",
                    f"{cluster['revenue_share']:.2f}%",
                )

                metric_col2.metric(
                    "Repeat customers",
                    f"{cluster['repeat_customer_percentage']:.2f}%",
                )


with summary_col:
    st.markdown("#### Cluster composition")

    for item in clusters:
        st.metric(
            label=f"Cluster {item['cluster_id']}",
            value=format_number(item["customer_count"]),
            delta=f"{item['percentage']:.2f}% of customers",
            delta_color="off",
        )

    st.caption(f"Total analyzed customers: {format_number(total_customers)}")

st.divider()

# -------------------------------------------------------------------
# Model information
# -------------------------------------------------------------------

st.subheader("Model Information")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Model", model["model_name"])

with col2:
    st.metric("Version", model["model_version"])

with col3:
    st.metric("Alias", model["model_alias"])

with col4:
    st.metric(
        "Customers Analyzed",
        format_number(total_customers),
    )

with st.expander("Inference details"):
    st.write(f"**MLflow Run ID:** `{model['model_run_id']}`")
    st.write(f"**Batch ID:** `{model['batch_id']}`")
    st.write(f"**Source table:** `{model['source_table']}`")
    st.write(f"**Inference timestamp:** {format_datetime(model['inference_timestamp'])}")

st.divider()

# -------------------------------------------------------------------
# RFM x K-Means detailed profiles
# -------------------------------------------------------------------

st.subheader("Detailed RFM × K-Means Profiles")

st.caption(
    "Compare customer behavior, historical value and repeat-purchase "
    "rates within each RFM segment and K-Means cluster intersection."
)

try:
    profiles_data = client.get_rfm_cluster_profiles()
    profile_cells = profiles_data.get("cells", [])

    if not isinstance(profile_cells, list) or not all(
        isinstance(item, dict) for item in profile_cells
    ):
        raise ValueError("Invalid RFM cluster profile response.")

except Exception as exc:
    st.error("Unable to load detailed RFM and K-Means profiles.")
    st.exception(exc)
    profile_cells = []

if not profile_cells:
    st.info("No detailed RFM and K-Means profiles available.")
else:
    segment_options = sorted({str(item["rfm_segment"]) for item in profile_cells})
    profile_cluster_options = sorted(
        {int(get_numeric_value(item, "cluster_id")) for item in profile_cells}
    )

    filter_col, cluster_filter_col = st.columns(2)

    with filter_col:
        selected_segment = st.selectbox(
            "RFM segment",
            options=["All segments", *segment_options],
            key="profile_rfm_segment",
        )

    with cluster_filter_col:
        selected_profile_cluster = st.selectbox(
            "K-Means cluster",
            options=["All clusters", *profile_cluster_options],
            format_func=lambda value: value if isinstance(value, str) else f"Cluster {value}",
            key="profile_cluster",
        )

    filtered_profiles = [
        item
        for item in profile_cells
        if (selected_segment == "All segments" or item["rfm_segment"] == selected_segment)
        and (
            selected_profile_cluster == "All clusters"
            or item["cluster_id"] == selected_profile_cluster
        )
    ]

    if not filtered_profiles:
        st.info("No intersections match the selected filters.")
    else:
        filtered_customers = sum(
            int(get_numeric_value(item, "customer_count")) for item in filtered_profiles
        )

        def weighted_average(field: str) -> float:
            return (
                sum(
                    get_numeric_value(item, field) * get_numeric_value(item, "customer_count")
                    for item in filtered_profiles
                )
                / filtered_customers
            )

        total_revenue = sum(get_numeric_value(item, "total_revenue") for item in filtered_profiles)

        avg_recency = weighted_average("avg_recency")
        avg_frequency = weighted_average("avg_frequency")
        avg_monetary = weighted_average("avg_monetary")
        repeat_percentage = weighted_average("repeat_customer_percentage")

        metric_cols = st.columns(5)

        metric_cols[0].metric(
            "Customers",
            format_number(filtered_customers),
        )
        metric_cols[1].metric(
            "Avg. Recency",
            f"{avg_recency:.1f} days",
        )
        metric_cols[2].metric(
            "Avg. Frequency",
            f"{avg_frequency:.2f}",
        )
        metric_cols[3].metric(
            "Avg. Monetary",
            format_compact_currency(avg_monetary),
        )
        metric_cols[4].metric(
            "Repeat Customers",
            f"{repeat_percentage:.2f}%",
        )

        st.metric(
            "Historical Revenue",
            format_compact_currency(total_revenue),
        )

        st.dataframe(
            build_profile_table(filtered_profiles),
            width="stretch",
            hide_index=True,
        )

        st.caption(
            "Percentages are calculated against the complete RFM segment "
            "or K-Means cluster, not just the filtered rows. Revenue share "
            "represents each intersection's share of total historical revenue."
        )

# -------------------------------------------------------------------
# RFM X KMeans
# -------------------------------------------------------------------

st.subheader("RFM × K-Means comparison")

st.caption(
    "Explore how traditional RFM segments are distributed "
    "across the clusters identified by K-Means."
)

if not comparison_cells:
    st.info("No RFM and K-Means comparison data available.")
else:
    segment_order = [
        "Champions",
        "Loyal High Value",
        "High Value One-Time",
        "Recent One-Time Buyers",
        "At Risk High Value",
        "Low Value Inactive",
        "Other / Developing",
    ]

    heatmap = (
        alt.Chart(alt.Data(values=comparison_cells))  # type: ignore[no-untyped-call]
        .mark_rect(cornerRadius=3)
        .encode(
            x=alt.X(
                "cluster_id:O",
                title="K-Means cluster",
                sort=[0, 1, 2, 3],
            ),
            y=alt.Y(
                "rfm_segment:N",
                title="RFM segment",
                sort=segment_order,
            ),
            color=alt.Color(
                "customer_count:Q",
                title="Customers",
                scale=alt.Scale(scheme="blues"),
            ),
            tooltip=[
                alt.Tooltip("rfm_segment:N", title="RFM segment"),
                alt.Tooltip("cluster_id:O", title="Cluster"),
                alt.Tooltip(
                    "customer_count:Q",
                    title="Customers",
                    format=",",
                ),
                alt.Tooltip(
                    "segment_percentage:Q",
                    title="% of RFM segment",
                    format=".2f",
                ),
                alt.Tooltip(
                    "cluster_percentage:Q",
                    title="% of cluster",
                    format=".2f",
                ),
            ],
        )
        .properties(height=320)
    )

    st.altair_chart(heatmap, use_container_width=True)

    st.markdown("**How to interpret the matrix**")

    st.write(
        "- Darker cells represent a larger number of customers.\n"
        "- % of RFM segment indicates how much of an RFM segment "
        "belongs to a particular cluster.\n"
        "- % of cluster indicates how much of a cluster belongs "
        "to a particular RFM segment."
    )

st.divider()

# -------------------------------------------------------------------
# Customer exploration
# -------------------------------------------------------------------

st.subheader("Explore Customers")

cluster_ids = sorted(item["cluster_id"] for item in clusters)

cluster_counts = {item["cluster_id"]: item["customer_count"] for item in clusters}

cluster_percentages = {item["cluster_id"]: item["percentage"] for item in clusters}

# Initialize widget state before creating widgets.
if "selected_cluster" not in st.session_state:
    st.session_state["selected_cluster"] = cluster_ids[0]

if st.session_state["selected_cluster"] not in cluster_ids:
    st.session_state["selected_cluster"] = cluster_ids[0]
    st.session_state["cluster_page"] = 1

if "cluster_page_size" not in st.session_state:
    st.session_state["cluster_page_size"] = 20

# Three controls share one row. Streamlit adapts columns on narrow screens.
filter_col, size_col, page_col = st.columns(
    [1.2, 0.2, 0.2],
    vertical_alignment="bottom",
)

with filter_col:
    selected_cluster = st.selectbox(
        "Cluster",
        options=cluster_ids,
        format_func=lambda cluster_id: (
            f"Cluster {cluster_id} ({cluster_percentages[cluster_id]:.1f}%)"
        ),
        key="selected_cluster",
        on_change=reset_page,
    )

with size_col:
    page_size = st.selectbox(
        "Customers per page",
        options=[10, 20, 50, 100],
        key="cluster_page_size",
        on_change=reset_page,
    )

# Fetch the first page to obtain the total number of customers.
try:
    first_page = client.get_cluster_customers(
        cluster_id=selected_cluster,
        limit=page_size,
        offset=0,
    )

except Exception as exc:
    st.error("Unable to load customers for this cluster.")
    st.exception(exc)
    st.stop()

cluster_customer_count = first_page["total_customers"]

total_pages = max(
    1,
    math.ceil(cluster_customer_count / page_size),
)

st.session_state["cluster_total_pages"] = total_pages

# Keep the current page valid if the number of pages changes.
st.session_state["cluster_page"] = min(
    st.session_state["cluster_page"],
    total_pages,
)

# Page navigation.
with page_col:
    # with number_col:
    selected_page = st.number_input(
        "Page",
        min_value=1,
        max_value=total_pages,
        step=1,
        key="cluster_page",
    )

# -------------------------------------------------------------------
# Load selected page
# -------------------------------------------------------------------

offset = (selected_page - 1) * page_size

try:
    if offset == 0:
        customer_data = first_page
    else:
        customer_data = client.get_cluster_customers(
            cluster_id=selected_cluster,
            limit=page_size,
            offset=offset,
        )

except Exception as exc:
    st.error("Unable to load the selected page.")
    st.exception(exc)
    st.stop()

customers = customer_data["customers"]

start_record = offset + 1 if cluster_customer_count > 0 else 0
end_record = min(
    offset + len(customers),
    cluster_customer_count,
)

st.caption(
    f"Showing {format_number(start_record)}–"
    f"{format_number(end_record)} of "
    f"{format_number(cluster_customer_count)} customers "
    f"in Cluster {selected_cluster}. "
    f"Page {selected_page} of {total_pages}."
)

if customers:
    customer_table = [
        {
            "Customer": item["customer_id"],
            "Orders": format_number(item["total_orders"]),
            "Total Spent": format_compact_currency(item["total_spent"]),
            "Recency (days)": format_number(item["recency"]),
            "Frequency": format_number(item["frequency"]),
            "Monetary": format_compact_currency(item["monetary"]),
        }
        for item in customers
    ]

    st.dataframe(
        customer_table,
        width="stretch",
        hide_index=True,
    )
else:
    st.info("No customers found in this cluster.")

st.divider()

# -------------------------------------------------------------------
# Interpretation
# -------------------------------------------------------------------

st.subheader("How to Interpret These Clusters")

st.markdown(
    """
    K-Means groups customers according to similarities in their
    behavioral features:

    - **Recency:** time since the customer's last purchase.
    - **Frequency:** number of delivered orders.
    - **Monetary:** historical spending.

    Cluster IDs are machine-generated labels. A lower cluster number
    does not mean better or worse customers.

    These clusters complement the business-oriented RFM segments.
    Interpret each group by examining its behavioral profile rather
    than treating its cluster number as a ranking.
    """
)
