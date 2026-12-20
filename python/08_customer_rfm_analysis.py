
# ==========================================
# PROJECT: E-Commerce Business Analytics
# FILE: 08_customer_rfm_analysis.py
# ==========================================

import pandas as pd
import numpy as np
import psycopg
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from pathlib import Path
from getpass import getpass


# ==========================================
# 1. PROJECT PATHS
# ==========================================

project_dir = Path(__file__).resolve().parent.parent

report_dir = project_dir / "reports" / "rfm"
chart_dir = report_dir / "figures"

report_dir.mkdir(parents=True, exist_ok=True)
chart_dir.mkdir(parents=True, exist_ok=True)

plt.style.use("default")


# ==========================================
# 2. DATABASE CONNECTION
# ==========================================

password = getpass(
    "Enter PostgreSQL password (Enter if none): "
)

print("\nConnecting to PostgreSQL...")

query = """
    SELECT
        c.customer_unique_id,
        o.order_id,
        o.order_purchase_timestamp,
        (oi.price * 100)::BIGINT AS price_cents

    FROM public.customers AS c

    INNER JOIN public.orders AS o
        ON c.customer_id = o.customer_id

    INNER JOIN public.order_items AS oi
        ON o.order_id = oi.order_id

    WHERE o.order_status = 'delivered';
"""

with psycopg.connect(
    host="localhost",
    port=5432,
    dbname="ecommerce_analytics",
    user="postgres",
    password=password
) as conn:

    with conn.cursor() as cur:

        cur.execute(query)

        columns = [
            col.name for col in cur.description
        ]

        transactions = pd.DataFrame(
            cur.fetchall(),
            columns=columns
        )

print("Connected successfully!")
print("Delivered item records:", len(transactions))


# ==========================================
# 3. PREPARE TRANSACTION DATA
# ==========================================

transactions["order_purchase_timestamp"] = (
    pd.to_datetime(
        transactions["order_purchase_timestamp"]
    )
)

transactions["price_cents"] = (
    transactions["price_cents"].astype("int64")
)

required_columns = [
    "customer_unique_id",
    "order_id",
    "order_purchase_timestamp",
    "price_cents"
]

if transactions[required_columns].isna().any().any():
    raise ValueError("Missing required RFM data.")

if transactions.empty:
    raise ValueError("No delivered transactions found.")


# ==========================================
# 4. DEFINE HISTORICAL REFERENCE DATE
# ==========================================

analysis_date = (
    transactions["order_purchase_timestamp"]
    .max()
    .normalize()
    + pd.Timedelta(days=1)
)

print("\nAnalysis date:", analysis_date.date())


# ==========================================
# 5. CALCULATE CUSTOMER RFM METRICS
# ==========================================

rfm = (

    transactions
    .groupby("customer_unique_id")
    .agg(

        last_purchase_date=(
            "order_purchase_timestamp", "max"
        ),

        frequency=(
            "order_id", "nunique"
        ),

        monetary_cents=(
            "price_cents", "sum"
        )

    )
    .reset_index()

)

rfm["last_purchase_date"] = (
    rfm["last_purchase_date"].dt.normalize()
)

rfm["recency"] = (

    analysis_date - rfm["last_purchase_date"]

).dt.days

rfm["monetary"] = (
    rfm["monetary_cents"] / 100
)

rfm["analysis_date"] = analysis_date

print("\nRFM METRICS")
print(rfm.head().to_string(index=False))

print("\nPurchasing customers:", len(rfm))


# ==========================================
# 6. REPRODUCE POSTGRESQL NTILE
# ==========================================

def ntile_scores(
    dataframe,
    sort_column,
    ascending,
    buckets=5
):

    ordered = dataframe.sort_values(

        by=[
            sort_column,
            "customer_unique_id"
        ],

        ascending=[
            ascending,
            True
        ]

    )

    n = len(ordered)

    quotient, remainder = divmod(
        n, buckets
    )

    bucket_sizes = [

        quotient + (1 if i < remainder else 0)

        for i in range(buckets)

    ]

    scores = np.repeat(

        np.arange(1, buckets + 1),

        bucket_sizes

    )

    return pd.Series(

        scores,

        index=ordered.index

    ).reindex(dataframe.index)


# ==========================================
# 7. ASSIGN RFM SCORES
# ==========================================

# Lower recency is better.

rfm["r_score"] = ntile_scores(

    rfm,
    sort_column="recency",
    ascending=False

)

# Frequency uses fixed thresholds because
# most customers have only one purchase.

rfm["f_score"] = np.select(

    [
        rfm["frequency"] == 1,
        rfm["frequency"] == 2,
        rfm["frequency"] == 3
    ],

    [
        1,
        3,
        4
    ],

    default=5

)

# Higher monetary value is better.

rfm["m_score"] = ntile_scores(

    rfm,
    sort_column="monetary_cents",
    ascending=True

)

rfm["rfm_score"] = (

    rfm["r_score"].astype(str)

    + rfm["f_score"].astype(str)

    + rfm["m_score"].astype(str)

)


# ==========================================
# 8. CUSTOMER SEGMENTATION
# ==========================================

conditions = [

    (rfm["r_score"] >= 4)
    & (rfm["f_score"] >= 3)
    & (rfm["m_score"] >= 4),

    (rfm["frequency"] > 1)
    & (rfm["r_score"] >= 3),

    (rfm["frequency"] > 1)
    & (rfm["r_score"] <= 2),

    (rfm["frequency"] == 1)
    & (rfm["m_score"] >= 4),

    (rfm["frequency"] == 1)
    & (rfm["r_score"] >= 4),

    (rfm["r_score"] <= 2)

]

segments = [

    "Champions",

    "Loyal Customers",

    "At Risk Repeat Customers",

    "High Value One-Time",

    "Recent Customers",

    "Inactive One-Time"

]

rfm["customer_segment"] = np.select(

    conditions,

    segments,

    default="Other Customers"

)


# ==========================================
# 9. SEGMENT-LEVEL BUSINESS ANALYSIS
# ==========================================

segment_summary = (

    rfm
    .groupby("customer_segment")
    .agg(

        total_customers=(
            "customer_unique_id", "count"
        ),

        average_recency=(
            "recency", "mean"
        ),

        average_frequency=(
            "frequency", "mean"
        ),

        average_spending=(
            "monetary", "mean"
        ),

        total_sales_cents=(
            "monetary_cents", "sum"
        )

    )
    .reset_index()

)

segment_summary["total_sales"] = (

    segment_summary["total_sales_cents"] / 100

)

segment_summary["customer_percentage"] = (

    100
    * segment_summary["total_customers"]
    / len(rfm)

)

segment_summary["sales_percentage"] = (

    100
    * segment_summary["total_sales_cents"]
    / rfm["monetary_cents"].sum()

)

segment_summary = (

    segment_summary
    .sort_values(
        "total_sales_cents",
        ascending=False
    )
    .reset_index(drop=True)

)

print("\nCUSTOMER SEGMENT SUMMARY")

print(

    segment_summary
    .drop(columns="total_sales_cents")
    .round(2)
    .to_string(index=False)

)


# ==========================================
# 10. EXPORT CSV REPORTS
# ==========================================

rfm_columns = [

    "customer_unique_id",
    "recency",
    "frequency",
    "monetary",
    "last_purchase_date",
    "analysis_date",
    "r_score",
    "f_score",
    "m_score",
    "rfm_score",
    "customer_segment"

]

rfm[rfm_columns].sort_values(

    ["monetary", "customer_unique_id"],

    ascending=[False, True]

).to_csv(

    report_dir / "rfm_customer_metrics.csv",

    index=False,

    float_format="%.2f"

)

segment_summary.drop(

    columns="total_sales_cents"

).to_csv(

    report_dir / "rfm_segment_summary.csv",

    index=False,

    float_format="%.2f"

)


# ==========================================
# 11. VISUALISATION HELPER
# ==========================================

def save_chart(filename):

    plt.tight_layout()

    plt.savefig(

        chart_dir / filename,

        dpi=200,

        bbox_inches="tight"

    )

    plt.close()

    print("Chart saved:", filename)


# ==========================================
# 12. CUSTOMER SEGMENT DISTRIBUTION
# ==========================================

plot_data = segment_summary.sort_values(
    "total_customers"
)

plt.figure(figsize=(12, 6))

bars = plt.barh(

    plot_data["customer_segment"],

    plot_data["total_customers"],

    color="#397ab3"

)

for bar in bars:

    width = bar.get_width()

    plt.text(

        width + 300,

        bar.get_y() + bar.get_height() / 2,

        f"{width:,.0f}",

        va="center"

    )

plt.xlim(
    0,
    plot_data["total_customers"].max() * 1.18
)

plt.title("RFM Customer Segment Distribution")

plt.xlabel("Number of Customers")

plt.ylabel("Customer Segment")

save_chart("01_customer_segments.png")


# ==========================================
# 13. SALES CONTRIBUTION BY SEGMENT
# ==========================================

plot_data = segment_summary.sort_values(
    "total_sales"
)

plt.figure(figsize=(12, 6))

bars = plt.barh(

    plot_data["customer_segment"],

    plot_data["total_sales"],

    color="#218653"

)

for bar in bars:

    width = bar.get_width()

    plt.text(

        width + plot_data["total_sales"].max() * 0.01,

        bar.get_y() + bar.get_height() / 2,

        f"R$ {width:,.0f}",

        va="center"

    )

plt.xlim(

    0,

    plot_data["total_sales"].max() * 1.25

)

plt.title("Merchandise Sales by Customer Segment")

plt.xlabel("Merchandise Sales (BRL)")

plt.ylabel("Customer Segment")

plt.ticklabel_format(
    style="plain",
    axis="x"
)

save_chart("02_segment_sales.png")


# ==========================================
# 14. AVERAGE CUSTOMER SPENDING
# ==========================================

plot_data = segment_summary.sort_values(
    "average_spending"
)

plt.figure(figsize=(12, 6))

bars = plt.barh(

    plot_data["customer_segment"],

    plot_data["average_spending"],

    color="#d99a46"

)

for bar in bars:

    width = bar.get_width()

    plt.text(

        width + plot_data["average_spending"].max() * 0.01,

        bar.get_y() + bar.get_height() / 2,

        f"R$ {width:,.2f}",

        va="center"

    )

plt.xlim(

    0,

    plot_data["average_spending"].max() * 1.25

)

plt.title("Average Spending per Customer by Segment")

plt.xlabel("Average Customer Spending (BRL)")

plt.ylabel("Customer Segment")

save_chart("03_average_customer_spending.png")


# ==========================================
# 15. CUSTOMER PARETO ANALYSIS
# ==========================================

pareto = rfm.sort_values(

    ["monetary_cents", "customer_unique_id"],

    ascending=[False, True]

).copy()

total_cents = pareto["monetary_cents"].sum()

pareto["cumulative_cents"] = (

    pareto["monetary_cents"].cumsum()

)

pareto["customer_percentage"] = (

    np.arange(1, len(pareto) + 1)
    / len(pareto) * 100

)

pareto["cumulative_sales_percentage"] = (

    pareto["cumulative_cents"]
    / total_cents * 100

)

# Include the customer who crosses 80%.

customers_for_80 = int(

    (

        5 * (
            pareto["cumulative_cents"]
            - pareto["monetary_cents"]
        )

        < 4 * total_cents

    ).sum()

)

pareto_percentage = (

    customers_for_80 / len(pareto) * 100

)

print("\nPARETO ANALYSIS")

print("Total customers:", len(pareto))

print(
    "Customers generating 80% of sales:",
    customers_for_80
)

print(
    "Customer percentage:",
    f"{pareto_percentage:.2f}%"
)

plt.figure(figsize=(10, 6))

plt.plot(

    np.r_[0, pareto["customer_percentage"]],

    np.r_[0, pareto["cumulative_sales_percentage"]],

    color="#218653",

    linewidth=2.5,

    label="Actual sales concentration"

)

plt.plot(

    [0, 100],

    [0, 100],

    linestyle="--",

    color="gray",

    label="Equal contribution"

)

plt.axhline(
    80,
    color="gray",
    linestyle=":"
)

plt.axvline(

    pareto_percentage,

    color="#d99a46",

    linestyle="--"

)

plt.scatter(

    pareto_percentage,

    80,

    color="#d99a46",

    zorder=5

)

plt.annotate(

    f"{pareto_percentage:.2f}% of customers\n"
    "generate 80% of sales",

    xy=(pareto_percentage, 80),

    xytext=(10, 90),

    arrowprops={"arrowstyle": "->"}

)

plt.title("Customer Pareto Analysis")

plt.xlabel("Cumulative Customers (%)")

plt.ylabel("Cumulative Merchandise Sales (%)")

plt.xlim(0, 100)

plt.ylim(0, 105)

plt.legend(loc="lower right")

save_chart("04_customer_pareto.png")


# ==========================================
# 16. VALIDATE AGAINST SQL RESULTS
# ==========================================

expected_segments = {

    "High Value One-Time": 35206,

    "Inactive One-Time": 22559,

    "Recent Customers": 21662,

    "Other Customers": 11130,

    "Champions": 931,

    "At Risk Repeat Customers": 992,

    "Loyal Customers": 878

}

actual_segments = (

    rfm["customer_segment"]
    .value_counts()
    .to_dict()

)

validation_results = []


def validate(metric, actual, expected):

    validation_results.append({

        "metric": metric,

        "actual": actual,

        "expected": expected,

        "status": (
            "PASS"
            if actual == expected
            else "CHECK"
        )

    })


for segment, expected in expected_segments.items():

    validate(

        segment,

        actual_segments.get(segment, 0),

        expected

    )

validate(
    "Total customers",
    len(rfm),
    93358
)

validate(
    "Total delivered orders",
    int(rfm["frequency"].sum()),
    96478
)

validate(
    "Repeat customers",
    int(rfm["frequency"].gt(1).sum()),
    2801
)

validate(
    "Total merchandise sales (cents)",
    int(rfm["monetary_cents"].sum()),
    1322149811
)

validate(
    "Customers generating 80% of sales",
    customers_for_80,
    42009
)

validation_df = pd.DataFrame(
    validation_results
)

validation_df.to_csv(

    report_dir / "rfm_validation.csv",

    index=False

)

print("\nSQL RECONCILIATION")

print(
    validation_df.to_string(index=False)
)


# ==========================================
# 17. FINAL SUMMARY
# ==========================================

print("\n" + "=" * 60)

print("RFM customer analysis completed!")

print("Total customers:", len(rfm))

print("Total segments:", rfm["customer_segment"].nunique())

print("Reports saved in:", report_dir)

print("Charts saved in:", chart_dir)

if validation_df["status"].eq("PASS").all():

    print("All RFM validation checks passed!")

else:

    print("Some RFM checks require investigation.")

print("=" * 60)
