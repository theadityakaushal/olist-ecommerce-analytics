
# ==========================================
# PROJECT: E-Commerce Business Analytics
# FILE: 10_tableau_data_preparation.py
# ==========================================

import pandas as pd
import numpy as np
import psycopg

from pathlib import Path
from getpass import getpass


# ==========================================
# 1. PROJECT PATHS
# ==========================================

project_dir = Path(__file__).resolve().parent.parent

output_dir = project_dir / "dashboards" / "tableau_data"

output_dir.mkdir(parents=True, exist_ok=True)

report_dir = project_dir / "reports"


# ==========================================
# 2. DATABASE CONNECTION
# ==========================================

password = getpass(
    "Enter PostgreSQL password (Enter if none): "
)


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


print("\nConnecting to PostgreSQL...")


# ==========================================
# 3. ORDER-LEVEL DATASET
# ==========================================

order_query = """
    WITH item_summary AS (

        SELECT
            order_id,
            COUNT(*) AS total_items,
            SUM(price) AS merchandise_value,
            SUM(freight_value) AS freight_value

        FROM public.order_items

        GROUP BY order_id

    ),

    payment_summary AS (

        SELECT
            order_id,
            SUM(payment_value) AS total_payment

        FROM public.payments

        GROUP BY order_id

    ),

    review_summary AS (

        SELECT
            order_id,
            COUNT(review_score) AS review_count,
            SUM(review_score) AS review_score_sum,
            AVG(review_score) AS average_review_score

        FROM public.reviews

        GROUP BY order_id

    )

    SELECT
        o.order_id,
        c.customer_unique_id,
        c.customer_state,
        o.order_status,

        o.order_purchase_timestamp,
        o.order_delivered_customer_date,
        o.order_estimated_delivery_date,

        COALESCE(i.total_items, 0)
            AS total_items,

        COALESCE(i.merchandise_value, 0)
            AS merchandise_value,

        COALESCE(i.freight_value, 0)
            AS freight_value,

        p.total_payment,

        COALESCE(r.review_count, 0)
            AS review_count,

        COALESCE(r.review_score_sum, 0)
            AS review_score_sum,

        r.average_review_score

    FROM public.orders AS o

    INNER JOIN public.customers AS c
        ON o.customer_id = c.customer_id

    LEFT JOIN item_summary AS i
        ON o.order_id = i.order_id

    LEFT JOIN payment_summary AS p
        ON o.order_id = p.order_id

    LEFT JOIN review_summary AS r
        ON o.order_id = r.order_id

    ORDER BY o.order_id;
"""


# ==========================================
# 4. PRODUCT CATEGORY DATASET
# ==========================================

category_query = """
    SELECT

        DATE_TRUNC(
            'month',
            o.order_purchase_timestamp
        )::DATE AS order_month,

        c.customer_state,

        COALESCE(
            p.product_category_name_english,
            'Unknown'
        ) AS category,

        COUNT(*) AS items_sold,

        SUM(oi.price) AS total_sales,

        SUM(oi.freight_value) AS total_freight

    FROM public.order_items AS oi

    INNER JOIN public.orders AS o
        ON oi.order_id = o.order_id

    INNER JOIN public.customers AS c
        ON o.customer_id = c.customer_id

    LEFT JOIN public.products AS p
        ON oi.product_id = p.product_id

    WHERE o.order_status = 'delivered'

    GROUP BY 1, 2, 3

    ORDER BY 1, 2, 3;
"""


# ==========================================
# 5. REVIEW DISTRIBUTION DATASET
# ==========================================

review_query = """
    SELECT
        review_score,
        COUNT(*) AS total_reviews

    FROM public.reviews

    GROUP BY review_score

    ORDER BY review_score;
"""


# ==========================================
# 6. EXTRACT DATABASE DATA
# ==========================================

with psycopg.connect(
    host="localhost",
    port=5432,
    dbname="ecommerce_analytics",
    user="postgres",
    password=password
) as conn:

    orders = read_query(conn, order_query)

    categories = read_query(conn, category_query)

    review_distribution = read_query(
        conn, review_query
    )

print("Connected successfully!")

print("Order records:", len(orders))
print("Category records:", len(categories))

if not orders["order_id"].is_unique:
    raise ValueError("Duplicate order IDs found.")


# ==========================================
# 7. CONVERT DATA TYPES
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


numeric_columns = [

    "total_items",
    "merchandise_value",
    "freight_value",
    "total_payment",
    "review_count",
    "review_score_sum",
    "average_review_score"

]

for column in numeric_columns:

    orders[column] = pd.to_numeric(
        orders[column]
    )


for column in [

    "total_sales",
    "total_freight",
    "items_sold"

]:

    categories[column] = pd.to_numeric(
        categories[column]
    )


# ==========================================
# 8. CREATE TIME DIMENSIONS
# ==========================================

orders["purchase_date"] = (

    orders["order_purchase_timestamp"]
    .dt.normalize()

)

orders["order_month"] = (

    orders["order_purchase_timestamp"]
    .dt.to_period("M")
    .dt.to_timestamp()

)

orders["order_year"] = (

    orders["order_purchase_timestamp"]
    .dt.year

)

orders["order_quarter"] = (

    orders["order_purchase_timestamp"]
    .dt.quarter

)

orders["country"] = "Brazil"

categories["country"] = "Brazil"


# ==========================================
# 9. CALCULATE BUSINESS METRICS
# ==========================================

orders["delivered_flag"] = (

    orders["order_status"]
    .eq("delivered")
    .astype(int)

)

orders["canceled_flag"] = (

    orders["order_status"]
    .eq("canceled")
    .astype(int)

)

orders["delivered_sales"] = np.where(

    orders["delivered_flag"] == 1,

    orders["merchandise_value"],

    0

)

orders["delivered_freight"] = np.where(

    orders["delivered_flag"] == 1,

    orders["freight_value"],

    0

)


# ==========================================
# 10. DELIVERY PERFORMANCE
# ==========================================

eligible = (

    orders["delivered_flag"].eq(1)

    & orders[
        "order_delivered_customer_date"
    ].notna()

    & orders[
        "order_estimated_delivery_date"
    ].notna()

)

on_time = (

    orders[
        "order_delivered_customer_date"
    ].dt.normalize()

    <=

    orders[
        "order_estimated_delivery_date"
    ].dt.normalize()

)

orders["delivery_performance"] = np.select(

    [
        eligible & on_time,
        eligible & ~on_time
    ],

    [
        "On Time",
        "Late"
    ],

    default="Not Evaluated"

)

orders["evaluated_delivery_flag"] = (

    eligible.astype(int)

)

orders["on_time_flag"] = (

    (eligible & on_time).astype(int)

)

orders["late_flag"] = (

    (eligible & ~on_time).astype(int)

)

orders["delivery_days"] = (

    orders["order_delivered_customer_date"]

    - orders["order_purchase_timestamp"]

).dt.total_seconds() / 86400

orders.loc[

    (~eligible)

    | (orders["delivery_days"] < 0),

    "delivery_days"

] = np.nan


# ==========================================
# 11. REPEAT CUSTOMER FLAG
# ==========================================

customer_frequency = (

    orders[
        orders["delivered_flag"] == 1
    ]
    .groupby("customer_unique_id")
    ["order_id"]
    .nunique()

)

orders["customer_delivered_orders"] = (

    orders["customer_unique_id"]
    .map(customer_frequency)
    .fillna(0)
    .astype(int)

)

orders["repeat_customer_flag"] = (

    orders["customer_delivered_orders"]
    .gt(1)
    .astype(int)

)


# ==========================================
# 12. REPLACE ORIGINAL IDENTIFIERS
# ==========================================

# Use synthetic keys in the dashboard data.
# Do not export original customer/order IDs.

orders["order_key"] = np.arange(
    1, len(orders) + 1
)

orders["customer_key"] = (

    pd.factorize(
        orders["customer_unique_id"],
        sort=True
    )[0] + 1

)


# ==========================================
# 13. SELECT TABLEAU ORDER FIELDS
# ==========================================

tableau_columns = [

    "order_key",
    "customer_key",
    "customer_state",
    "country",
    "order_status",
    "purchase_date",
    "order_month",
    "order_year",
    "order_quarter",
    "total_items",
    "merchandise_value",
    "freight_value",
    "total_payment",
    "delivered_sales",
    "delivered_freight",
    "delivered_flag",
    "canceled_flag",
    "delivery_performance",
    "evaluated_delivery_flag",
    "on_time_flag",
    "late_flag",
    "delivery_days",
    "review_count",
    "review_score_sum",
    "average_review_score",
    "customer_delivered_orders",
    "repeat_customer_flag"

]

tableau_orders = orders[tableau_columns].copy()


# ==========================================
# 14. REUSE RFM AND COHORT REPORTS
# ==========================================

rfm_segments = pd.read_csv(

    report_dir / "rfm" /
    "rfm_segment_summary.csv"

)

cohort_retention = pd.read_csv(

    report_dir / "cohort" /
    "cohort_retention_long.csv"

)

weighted_retention = pd.read_csv(

    report_dir / "cohort" /
    "weighted_retention.csv"

)

for column in ["cohort_month", "activity_month"]:

    cohort_retention[column] = pd.to_datetime(

        cohort_retention[column],
        format="%Y-%m"

    )


# ==========================================
# 15. VALIDATE BUSINESS METRICS
# ==========================================

total_sales = orders["delivered_sales"].sum()

unique_customers = orders["customer_key"].nunique()

delivered_count = orders["delivered_flag"].sum()

repeat_customers = customer_frequency.gt(1).sum()

on_time_rate = (

    100 * orders["on_time_flag"].sum()

    / orders["evaluated_delivery_flag"].sum()

)

average_review = (

    orders["review_score_sum"].sum()

    / orders["review_count"].sum()

)

checks = [

    ("Total orders", len(orders), 99441),

    ("Delivered orders", delivered_count, 96478),

    ("Canceled orders",
     orders["canceled_flag"].sum(), 625),

    ("Unique customers", unique_customers, 96096),

    ("Total merchandise sales",
     round(total_sales, 2), 13221498.11),

    ("Category merchandise sales",
     round(categories["total_sales"].sum(), 2),
     13221498.11),

    ("Purchasing customers",
     len(customer_frequency), 93358),

    ("Repeat customers",
     repeat_customers, 2801),

    ("On-time delivery rate",
     round(on_time_rate, 2), 93.23),

    ("Average review score",
     round(average_review, 2), 4.09),

    ("Total reviews",
     review_distribution["total_reviews"].sum(),
     99224),

    ("RFM customer count",
     rfm_segments["total_customers"].sum(), 93358),

    ("RFM merchandise sales",
     round(rfm_segments["total_sales"].sum(), 2),
     13221498.11),

    ("Cohort-month records",
     len(cohort_retention), 190)

]

validation = pd.DataFrame(

    checks,

    columns=["metric", "actual", "expected"]

)

validation["status"] = np.where(

    np.isclose(

        validation["actual"],
        validation["expected"],
        atol=0.000001,
        rtol=0

    ),

    "PASS",
    "CHECK"

)

validation.to_csv(

    report_dir / "tableau_validation.csv",

    index=False

)

print("\nTABLEAU DATA VALIDATION")

print(validation.to_string(index=False))

if not validation["status"].eq("PASS").all():

    raise ValueError(
        "Validation failed. Review the checks "
        "before exporting Tableau datasets."
    )


# ==========================================
# 16. EXPORT TABLEAU DATASETS
# ==========================================

datasets = {

    "tableau_orders.csv": tableau_orders,

    "tableau_category_sales.csv": categories,

    "tableau_review_distribution.csv":
        review_distribution,

    "tableau_rfm_segments.csv": rfm_segments,

    "tableau_cohort_retention.csv":
        cohort_retention,

    "tableau_weighted_retention.csv":
        weighted_retention

}

print("\nEXPORTING TABLEAU DATASETS")

for filename, dataframe in datasets.items():

    dataframe.to_csv(

        output_dir / filename,

        index=False,

        date_format="%Y-%m-%d"

    )

    print(

        f"{filename}: "
        f"{len(dataframe):,} rows"

    )


# ==========================================
# 17. FINAL SUMMARY
# ==========================================

print("\n" + "=" * 60)

print("Tableau data preparation completed!")

print("Total datasets:", len(datasets))

print("All Tableau validation checks passed!")

print("Datasets saved in:", output_dir)

print("=" * 60)
