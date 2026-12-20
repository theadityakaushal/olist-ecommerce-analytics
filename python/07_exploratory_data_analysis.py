
# ==========================================
# PROJECT: E-Commerce Business Analytics
# FILE: 07_exploratory_data_analysis.py
# ==========================================

import pandas as pd
import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns
import psycopg

from pathlib import Path
from getpass import getpass


# ==========================================
# 1. PROJECT PATHS
# ==========================================

project_dir = Path(__file__).resolve().parent.parent

report_dir = project_dir / "reports" / "eda"
chart_dir = report_dir / "figures"

report_dir.mkdir(parents=True, exist_ok=True)
chart_dir.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")

plt.rcParams["figure.dpi"] = 120


# ==========================================
# 2. DATABASE CONNECTION
# ==========================================

password = getpass(
    "Enter PostgreSQL password (Enter if none): "
)

print("\nConnecting to PostgreSQL...")


def read_query(conn, query):

    with conn.cursor() as cur:

        cur.execute(query)

        columns = [
            col.name for col in cur.description
        ]

        return pd.DataFrame(
            cur.fetchall(),
            columns=columns
        )


with psycopg.connect(
    host="localhost",
    port=5432,
    dbname="ecommerce_analytics",
    user="postgres",
    password=password
) as conn:

    print("Connected successfully!")

    # Extract orders and customer information

    orders = read_query(conn, """
        SELECT
            o.order_id,
            c.customer_unique_id,
            c.customer_state,
            o.order_status,
            o.order_purchase_timestamp,
            o.order_delivered_customer_date,
            o.order_estimated_delivery_date
        FROM public.orders AS o
        INNER JOIN public.customers AS c
            ON o.customer_id = c.customer_id
    """)

    # Extract items and product categories

    items = read_query(conn, """
        SELECT
            oi.order_id,
            oi.order_item_id,
            oi.product_id,
            oi.seller_id,
            oi.price,
            oi.freight_value,
            p.product_category_name_english
        FROM public.order_items AS oi
        INNER JOIN public.products AS p
            ON oi.product_id = p.product_id
    """)

    # Extract customer review records

    reviews = read_query(conn, """
        SELECT
            order_id,
            review_score
        FROM public.reviews
    """)


print("\nDATA EXTRACTED")
print("Orders:", len(orders))
print("Order items:", len(items))
print("Reviews:", len(reviews))


# ==========================================
# 3. DATA PREPARATION
# ==========================================

date_columns = [
    "order_purchase_timestamp",
    "order_delivered_customer_date",
    "order_estimated_delivery_date"
]

for column in date_columns:

    orders[column] = pd.to_datetime(
        orders[column]
    )


items["price"] = pd.to_numeric(
    items["price"]
)

items["freight_value"] = pd.to_numeric(
    items["freight_value"]
)

reviews["review_score"] = pd.to_numeric(
    reviews["review_score"]
)

items["product_category_name_english"] = (
    items["product_category_name_english"]
    .fillna("Unknown")
)


# ==========================================
# 4. PREPARE DELIVERED ORDERS
# ==========================================

delivered_orders = orders[
    orders["order_status"] == "delivered"
].copy()

delivered_items = items.merge(
    delivered_orders[
        [
            "order_id",
            "customer_unique_id",
            "customer_state",
            "order_purchase_timestamp"
        ]
    ],
    on="order_id",
    how="inner",
    validate="many_to_one"
)

delivered_items["order_month"] = (
    delivered_items["order_purchase_timestamp"]
    .dt.to_period("M")
    .astype(str)
)

# Calculate one merchandise value per order

order_values = (
    delivered_items
    .groupby("order_id")["price"]
    .sum()
    .reset_index(name="order_value")
)

delivered_orders = delivered_orders.merge(
    order_values,
    on="order_id",
    how="left",
    validate="one_to_one"
)


# ==========================================
# 5. DELIVERY PERFORMANCE
# ==========================================

delivery = delivered_orders.dropna(
    subset=[
        "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]
).copy()

delivery["delivery_performance"] = np.where(

    delivery[
        "order_delivered_customer_date"
    ].dt.normalize()

    <=

    delivery[
        "order_estimated_delivery_date"
    ].dt.normalize(),

    "On Time",
    "Late"
)

delivery["delivery_days"] = (

    delivery["order_delivered_customer_date"]
    - delivery["order_purchase_timestamp"]

).dt.total_seconds() / 86400

valid_duration = delivery[
    delivery["delivery_days"].notna()
    & (delivery["delivery_days"] >= 0)
].copy()


# ==========================================
# 6. KPI CALCULATIONS
# ==========================================

total_sales = delivered_items["price"].sum()

total_orders = len(orders)

delivered_count = len(delivered_orders)

unique_customers = (
    orders["customer_unique_id"].nunique()
)

average_order_value = (
    delivered_orders["order_value"].mean()
)

average_review_score = (
    reviews["review_score"].mean()
)

on_time_rate = (
    delivery["delivery_performance"]
    .eq("On Time")
    .mean() * 100
)

average_delivery_days = (
    valid_duration["delivery_days"].mean()
)

customer_frequency = (
    delivered_orders
    .groupby("customer_unique_id")["order_id"]
    .nunique()
)

repeat_customer_rate = (
    customer_frequency.gt(1).mean() * 100
)

kpis = {

    "Total Merchandise Sales": total_sales,

    "Total Orders": total_orders,

    "Delivered Orders": delivered_count,

    "Unique Customers": unique_customers,

    "Average Order Value": average_order_value,

    "Average Review Score": average_review_score,

    "On-Time Delivery Rate (%)": on_time_rate,

    "Average Delivery Days": average_delivery_days,

    "Repeat Customer Rate (%)": repeat_customer_rate

}

kpi_df = pd.DataFrame(
    list(kpis.items()),
    columns=["Metric", "Value"]
)

kpi_df["Value"] = kpi_df["Value"].round(2)

kpi_df.to_csv(
    report_dir / "eda_kpi_summary.csv",
    index=False
)

print("\nBUSINESS KPI SUMMARY")
print(kpi_df.to_string(index=False))


# ==========================================
# HELPER FUNCTION TO SAVE CHARTS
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
# 7. MONTHLY SALES ANALYSIS
# ==========================================

monthly_sales = (

    delivered_items
    .groupby("order_month")
    .agg(
        total_sales=("price", "sum"),
        delivered_orders=("order_id", "nunique"),
        items_sold=("order_item_id", "count")
    )
    .reset_index()

)

monthly_sales["average_order_value"] = (
    monthly_sales["total_sales"]
    / monthly_sales["delivered_orders"]
)

monthly_sales.round(2).to_csv(
    report_dir / "monthly_sales.csv",
    index=False
)

main_period = monthly_sales[
    monthly_sales["order_month"].between(
        "2017-01", "2018-08"
    )
]

plt.figure(figsize=(13, 6))

plt.plot(
    main_period["order_month"],
    main_period["total_sales"],
    marker="o",
    color="#218653",
    linewidth=2
)

plt.title("Monthly Delivered Merchandise Sales")
plt.xlabel("Purchase Month")
plt.ylabel("Merchandise Sales (BRL)")
plt.xticks(rotation=45)

plt.ticklabel_format(
    style="plain",
    axis="y"
)

save_chart("01_monthly_sales.png")


# ==========================================
# 8. PRODUCT CATEGORY SALES
# ==========================================

category_sales = (

    delivered_items
    .groupby("product_category_name_english")
    ["price"]
    .sum()
    .sort_values(ascending=False)

)

category_sales.round(2).to_csv(
    report_dir / "category_sales.csv",
    header=["total_sales"]
)

top_categories = category_sales.head(10)

plt.figure(figsize=(11, 6))

top_categories.sort_values().plot(
    kind="barh",
    color="#218653"
)

plt.title("Top 10 Product Categories by Sales")
plt.xlabel("Merchandise Sales (BRL)")
plt.ylabel("Product Category")

plt.ticklabel_format(
    style="plain",
    axis="x"
)

save_chart("02_category_sales.png")


# ==========================================
# 9. STATE-WISE SALES
# ==========================================

state_sales = (

    delivered_items
    .groupby("customer_state")["price"]
    .sum()
    .sort_values(ascending=False)

)

state_sales.round(2).to_csv(
    report_dir / "state_sales.csv",
    header=["total_sales"]
)

plt.figure(figsize=(10, 6))

state_sales.head(10).sort_values().plot(
    kind="barh",
    color="#397ab3"
)

plt.title("Top 10 States by Merchandise Sales")
plt.xlabel("Merchandise Sales (BRL)")
plt.ylabel("Customer State")

plt.ticklabel_format(
    style="plain",
    axis="x"
)

save_chart("03_state_sales.png")


# ==========================================
# 10. REVIEW SCORE DISTRIBUTION
# ==========================================

review_distribution = (

    reviews["review_score"]
    .value_counts()
    .sort_index()

)

review_distribution.to_csv(
    report_dir / "review_distribution.csv",
    header=["total_reviews"]
)

plt.figure(figsize=(9, 5))

review_distribution.plot(
    kind="bar",
    color=[
        "#c75b45",
        "#df9460",
        "#d9a441",
        "#78ad87",
        "#218653"
    ]
)

plt.title("Customer Review Score Distribution")
plt.xlabel("Review Score")
plt.ylabel("Number of Reviews")
plt.xticks(rotation=0)

save_chart("04_review_distribution.png")


# ==========================================
# 11. DELIVERY TIME DISTRIBUTION
# ==========================================

# Limit the chart to 60 days for readability.
# All valid durations remain in KPI calculations.

plot_delivery = valid_duration[
    valid_duration["delivery_days"] <= 60
]

excluded_from_chart = (
    len(valid_duration) - len(plot_delivery)
)

plt.figure(figsize=(11, 6))

sns.histplot(
    data=plot_delivery,
    x="delivery_days",
    bins=30,
    color="#397ab3"
)

plt.axvline(
    average_delivery_days,
    color="red",
    linestyle="--",
    label=f"Overall mean: {average_delivery_days:.2f} days"
)

plt.title("Delivery Duration Distribution (0–60 Days)")
plt.xlabel("Delivery Duration in Days")
plt.ylabel("Number of Orders")
plt.legend()

save_chart("05_delivery_duration.png")

print(
    "Deliveries above 60 days excluded "
    "from histogram:",
    excluded_from_chart
)


# ==========================================
# 12. DELIVERY PERFORMANCE VS RATINGS
# ==========================================

# Aggregate reviews before merging so each
# reviewed order has equal weight.

order_reviews = (

    reviews
    .groupby("order_id")["review_score"]
    .mean()
    .reset_index(name="average_review_score")

)

delivery_reviews = delivery.merge(

    order_reviews,
    on="order_id",
    how="inner",
    validate="one_to_one"

)

rating_comparison = (

    delivery_reviews
    .groupby("delivery_performance")
    .agg(
        reviewed_orders=("order_id", "count"),
        average_rating=(
            "average_review_score", "mean"
        )
    )

)

rating_comparison = rating_comparison.reindex(
    ["On Time", "Late"]
)

rating_comparison.round(2).to_csv(
    report_dir / "delivery_rating_analysis.csv"
)

plt.figure(figsize=(8, 5))

bars = plt.bar(

    rating_comparison.index,

    rating_comparison["average_rating"],

    color=["#218653", "#c75b45"],

    width=0.5

)

for bar in bars:

    height = bar.get_height()

    plt.text(
        bar.get_x() + bar.get_width() / 2,
        height + 0.08,
        f"{height:.2f}",
        ha="center",
        fontweight="bold"
    )

plt.title("Delivery Performance vs Customer Rating")
plt.xlabel("Delivery Performance")
plt.ylabel("Average Review Score")
plt.ylim(0, 5.3)

save_chart("06_delivery_vs_rating.png")


# ==========================================
# 13. ORDER STATUS DISTRIBUTION
# ==========================================

status_distribution = (
    orders["order_status"]
    .value_counts()
)

status_distribution.to_csv(
    report_dir / "order_status_distribution.csv",
    header=["total_orders"]
)

plt.figure(figsize=(9, 6))

status_distribution.sort_values().plot(
    kind="barh",
    color="#397ab3"
)

plt.title("Order Status Distribution")
plt.xlabel("Number of Orders")
plt.ylabel("Order Status")

save_chart("07_order_status.png")


# ==========================================
# 14. VALIDATE AGAINST SQL AND EXCEL
# ==========================================

print("\nDATA RECONCILIATION")

checks = {

    "Total orders":
        (total_orders, 99441),

    "Delivered orders":
        (delivered_count, 96478),

    "Unique customers":
        (unique_customers, 96096),

    "Merchandise sales":
        (round(total_sales, 2), 13221498.11),

    "Average order value":
        (round(average_order_value, 2), 137.04),

    "Average review score":
        (round(average_review_score, 2), 4.09),

    "On-time delivery rate":
        (round(on_time_rate, 2), 93.23),

    "Repeat customer rate":
        (round(repeat_customer_rate, 2), 3.00)

}

validation_results = []

for metric, (actual, expected) in checks.items():

    status = (
        "PASS"
        if np.isclose(
            actual,
            expected,
            atol=0.000001,
            rtol=0
        )
        else "CHECK"
    )

    validation_results.append({

        "metric": metric,
        "actual": actual,
        "expected": expected,
        "status": status

    })

validation_df = pd.DataFrame(
    validation_results
)

validation_df.to_csv(
    report_dir / "eda_validation.csv",
    index=False
)

print(validation_df.to_string(index=False))


# ==========================================
# 15. FINAL SUMMARY
# ==========================================

print("\nDELIVERY PERFORMANCE AND RATINGS")

print(
    rating_comparison.round(2).to_string()
)

print("\n" + "=" * 60)

print("Exploratory Data Analysis completed!")

print("Reports saved in:", report_dir)

print("Charts saved in:", chart_dir)

if validation_df["status"].eq("PASS").all():

    print("All KPI reconciliation checks passed!")

else:

    print("Some KPI checks require investigation.")

print("=" * 60)
