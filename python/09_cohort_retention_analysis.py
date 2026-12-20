
# ==========================================
# PROJECT: E-Commerce Business Analytics
# FILE: 09_cohort_retention_analysis.py
# ==========================================

import pandas as pd
import numpy as np
import psycopg
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import seaborn as sns

from pathlib import Path
from getpass import getpass


# ==========================================
# 1. PROJECT PATHS
# ==========================================

project_dir = Path(__file__).resolve().parent.parent

report_dir = project_dir / "reports" / "cohort"
chart_dir = report_dir / "figures"

report_dir.mkdir(parents=True, exist_ok=True)
chart_dir.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")

START_MONTH = pd.Period("2017-01", freq="M")
END_MONTH = pd.Period("2018-07", freq="M")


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


# Extract all historical delivered purchases
# before August 2018, including 2016 history.

purchase_query = """
    SELECT
        c.customer_unique_id,
        o.order_purchase_timestamp

    FROM public.customers AS c

    INNER JOIN public.orders AS o
        ON c.customer_id = o.customer_id

    WHERE o.order_status = 'delivered'

    AND o.order_purchase_timestamp
        < DATE '2018-08-01';
"""


# Independent SQL reference for validation

validation_query = """
    WITH customer_activity AS (

        SELECT DISTINCT
            c.customer_unique_id,

            DATE_TRUNC(
                'month',
                o.order_purchase_timestamp
            )::DATE AS activity_month

        FROM public.customers AS c

        INNER JOIN public.orders AS o
            ON c.customer_id = o.customer_id

        WHERE o.order_status = 'delivered'

        AND o.order_purchase_timestamp
            < DATE '2018-08-01'

    ),

    first_purchase AS (

        SELECT
            customer_unique_id,
            MIN(activity_month) AS cohort_month

        FROM customer_activity

        GROUP BY customer_unique_id

    ),

    cohort_sizes AS (

        SELECT
            cohort_month,
            COUNT(*) AS cohort_size

        FROM first_purchase

        WHERE cohort_month >= DATE '2017-01-01'

        GROUP BY cohort_month

    ),

    monthly_retention AS (

        SELECT
            f.cohort_month,
            a.activity_month,

            COUNT(DISTINCT a.customer_unique_id)
                AS active_customers

        FROM first_purchase AS f

        INNER JOIN customer_activity AS a
            ON f.customer_unique_id
               = a.customer_unique_id

        GROUP BY
            f.cohort_month,
            a.activity_month

    ),

    cohort_calendar AS (

        SELECT
            cohort_month,
            cohort_size,

            GENERATE_SERIES(
                cohort_month,
                DATE '2018-07-01',
                INTERVAL '1 month'
            )::DATE AS activity_month

        FROM cohort_sizes

    )

    SELECT

        TO_CHAR(
            c.cohort_month, 'YYYY-MM'
        ) AS cohort_month,

        (
            (
                EXTRACT(YEAR FROM c.activity_month)
                - EXTRACT(YEAR FROM c.cohort_month)
            ) * 12

            + EXTRACT(MONTH FROM c.activity_month)

            - EXTRACT(MONTH FROM c.cohort_month)

        )::INTEGER AS month_number,

        c.cohort_size,

        COALESCE(r.active_customers, 0)
            AS active_customers,

        ROUND(
            100.0 * COALESCE(r.active_customers, 0)
            / NULLIF(c.cohort_size, 0),
            2
        ) AS retention_percentage

    FROM cohort_calendar AS c

    LEFT JOIN monthly_retention AS r

        ON c.cohort_month = r.cohort_month

        AND c.activity_month = r.activity_month

    ORDER BY
        c.cohort_month,
        month_number;
"""


print("\nConnecting to PostgreSQL...")

with psycopg.connect(
    host="localhost",
    port=5432,
    dbname="ecommerce_analytics",
    user="postgres",
    password=password
) as conn:

    purchases = read_query(
        conn, purchase_query
    )

    sql_reference = read_query(
        conn, validation_query
    )

print("Connected successfully!")

print("Purchase records:", len(purchases))


# ==========================================
# 3. PREPARE CUSTOMER ACTIVITY
# ==========================================

purchases["order_purchase_timestamp"] = (
    pd.to_datetime(
        purchases["order_purchase_timestamp"]
    )
)

purchases["activity_month"] = (

    purchases["order_purchase_timestamp"]
    .dt.to_period("M")

)

activity = (

    purchases[
        [
            "customer_unique_id",
            "activity_month"
        ]
    ]
    .dropna()
    .drop_duplicates()
    .copy()

)

# Each customer appears only once per month.

activity["cohort_month"] = (

    activity
    .groupby("customer_unique_id")
    ["activity_month"]
    .transform("min")

)

# Exclude cohorts outside the analysis period.

activity = activity[

    activity["cohort_month"].between(
        START_MONTH, END_MONTH
    )

].copy()

print("\nCUSTOMER ACTIVITY")

print(activity.head().to_string(index=False))


# ==========================================
# 4. CALCULATE COHORT SIZES
# ==========================================

first_month_activity = activity[

    activity["activity_month"]
    == activity["cohort_month"]

]

cohort_sizes = (

    first_month_activity
    .groupby("cohort_month")
    ["customer_unique_id"]
    .nunique()

)

print("\nCOHORT SIZES")

print(cohort_sizes.to_string())


# ==========================================
# 5. COUNT MONTHLY ACTIVE CUSTOMERS
# ==========================================

monthly_activity = (

    activity
    .groupby(
        ["cohort_month", "activity_month"]
    )
    ["customer_unique_id"]
    .nunique()
    .reset_index(name="active_customers")

)


# ==========================================
# 6. CREATE COMPLETE COHORT CALENDAR
# ==========================================

calendar_rows = []

for cohort_month, cohort_size in (
    cohort_sizes.items()
):

    months = pd.period_range(

        start=cohort_month,
        end=END_MONTH,
        freq="M"

    )

    for month in months:

        calendar_rows.append({

            "cohort_month": cohort_month,

            "activity_month": month,

            "month_number":
                month.ordinal
                - cohort_month.ordinal,

            "cohort_size": cohort_size

        })

calendar = pd.DataFrame(calendar_rows)

cohort = calendar.merge(

    monthly_activity,

    on=[
        "cohort_month",
        "activity_month"
    ],

    how="left",

    validate="one_to_one"

)

cohort["active_customers"] = (

    cohort["active_customers"]
    .fillna(0)
    .astype(int)

)


# ==========================================
# 7. CALCULATE RETENTION PERCENTAGE
# ==========================================

cohort["retention_percentage"] = (

    100.0
    * cohort["active_customers"]
    / cohort["cohort_size"]

)

cohort["cohort_month"] = (

    cohort["cohort_month"].astype(str)

)

cohort["activity_month"] = (

    cohort["activity_month"].astype(str)

)

cohort = cohort.sort_values(

    ["cohort_month", "month_number"]

).reset_index(drop=True)

print("\nCOHORT RETENTION DATA")

print(
    cohort.head(20)
    .round(2)
    .to_string(index=False)
)


# ==========================================
# 8. CREATE RETENTION MATRICES
# ==========================================

retention_matrix = cohort.pivot(

    index="cohort_month",

    columns="month_number",

    values="retention_percentage"

)

customer_matrix = cohort.pivot(

    index="cohort_month",

    columns="month_number",

    values="active_customers"

)


# ==========================================
# 9. WEIGHTED RETENTION ANALYSIS
# ==========================================

weighted_retention = (

    cohort
    .groupby("month_number")
    .agg(

        eligible_cohorts=(
            "cohort_month", "nunique"
        ),

        eligible_customers=(
            "cohort_size", "sum"
        ),

        active_customers=(
            "active_customers", "sum"
        )

    )
    .reset_index()

)

weighted_retention["retention_percentage"] = (

    100.0
    * weighted_retention["active_customers"]
    / weighted_retention["eligible_customers"]

)

print("\nWEIGHTED MONTHLY RETENTION")

print(

    weighted_retention
    .round(2)
    .to_string(index=False)

)


# ==========================================
# 10. EXPORT CSV REPORTS
# ==========================================

cohort.to_csv(

    report_dir / "cohort_retention_long.csv",

    index=False,

    float_format="%.4f"

)

retention_matrix.round(2).to_csv(

    report_dir / "cohort_retention_matrix.csv"

)

customer_matrix.to_csv(

    report_dir / "cohort_customer_matrix.csv"

)

cohort_sizes.to_csv(

    report_dir / "cohort_sizes.csv",

    header=["cohort_size"]

)

weighted_retention.to_csv(

    report_dir / "weighted_retention.csv",

    index=False,

    float_format="%.4f"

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
# 12. CUSTOMER RETENTION HEATMAP
# ==========================================

# Exclude Month 0 because its 100% values
# would obscure the smaller retention rates.

heatmap_data = retention_matrix.drop(
    columns=0
)

plt.figure(figsize=(18, 10))

sns.heatmap(

    heatmap_data,

    annot=True,

    fmt=".2f",

    cmap="YlGnBu",

    vmin=0,

    mask=heatmap_data.isna(),

    linewidths=0.5,

    linecolor="white",

    annot_kws={"size": 8},

    cbar_kws={
        "label": "Retention Rate (%)"
    }

)

plt.title(

    "Customer Cohort Retention Heatmap\n"
    "Olist Marketplace | Jan 2017 - Jul 2018",

    fontsize=16,

    fontweight="bold"

)

plt.xlabel("Months Since First Purchase")

plt.ylabel("First Purchase Cohort")

plt.yticks(rotation=0)

save_chart("01_cohort_retention_heatmap.png")


# ==========================================
# 13. WEIGHTED RETENTION TREND
# ==========================================

trend = weighted_retention[

    weighted_retention["month_number"] > 0

]

plt.figure(figsize=(12, 6))

plt.plot(

    trend["month_number"],

    trend["retention_percentage"],

    marker="o",

    linewidth=2,

    color="#218653"

)

plt.title("Weighted Monthly Customer Retention")

plt.xlabel("Months Since First Purchase")

plt.ylabel("Retention Rate (%)")

plt.xticks(trend["month_number"])

plt.ylim(bottom=0)

save_chart("02_weighted_retention_trend.png")


# ==========================================
# 14. MONTHLY CUSTOMER ACQUISITION
# ==========================================

plt.figure(figsize=(13, 6))

plt.bar(

    cohort_sizes.index.astype(str),

    cohort_sizes.values,

    color="#397ab3"

)

plt.title("New Purchasing Customers by Cohort")

plt.xlabel("First Observed Purchase Month")

plt.ylabel("Number of New Customers")

plt.xticks(rotation=45)

save_chart("03_monthly_customer_acquisition.png")


# ==========================================
# 15. VALIDATE AGAINST POSTGRESQL
# ==========================================

comparison = cohort.merge(

    sql_reference,

    on=[
        "cohort_month",
        "month_number"
    ],

    how="outer",

    suffixes=("_py", "_sql"),

    indicator=True,

    validate="one_to_one"

)

validation_results = []


def validate(metric, condition):

    validation_results.append({

        "metric": metric,

        "status": (
            "PASS" if condition else "CHECK"
        )

    })


validate(

    "Total monthly cohorts",

    len(cohort_sizes) == 19

)

validate(

    "Total observable cohort-month cells",

    len(cohort) == 190

)

validate(

    "Python and SQL cohort-month keys",

    comparison["_merge"].eq("both").all()

)

validate(

    "Python and SQL cohort sizes",

    comparison["cohort_size_py"]
    .eq(comparison["cohort_size_sql"])
    .all()

)

validate(

    "Python and SQL active customer counts",

    comparison["active_customers_py"]
    .eq(comparison["active_customers_sql"])
    .all()

)

# SQL rounds retention to two decimal places.
# Allow only the expected rounding difference.

validate(

    "Python and SQL retention percentages",

    np.allclose(

        comparison[
            "retention_percentage_py"
        ].astype(float),

        comparison[
            "retention_percentage_sql"
        ].astype(float),

        atol=0.005000001,

        rtol=0

    )

)

month_zero = cohort[

    cohort["month_number"] == 0

]

validate(

    "Month 0 retention is 100 percent",

    month_zero["retention_percentage"]
    .eq(100)
    .all()

)

validate(

    "All retention percentages are valid",

    cohort["retention_percentage"]
    .between(0, 100)
    .all()

)

january = cohort[

    cohort["cohort_month"] == "2017-01"

].set_index("month_number")

january_counts = (
    january["active_customers"].to_dict()
)

validate(

    "January 2017 cohort size",

    january_counts.get(0) == 717

)

validate(

    "January 2017 Month 1 active customers",

    january_counts.get(1) == 2

)

validation_df = pd.DataFrame(
    validation_results
)

validation_df.to_csv(

    report_dir / "cohort_validation.csv",

    index=False

)

print("\nSQL RECONCILIATION")

print(
    validation_df.to_string(index=False)
)


# ==========================================
# 16. FINAL SUMMARY
# ==========================================

print("\n" + "=" * 60)

print("Customer cohort analysis completed!")

print("Total cohorts:", len(cohort_sizes))

print("Total cohort-month cells:", len(cohort))

print("Reports saved in:", report_dir)

print("Charts saved in:", chart_dir)

if validation_df["status"].eq("PASS").all():

    print("All cohort validation checks passed!")

else:

    print("Some cohort checks require investigation.")

print("=" * 60)
