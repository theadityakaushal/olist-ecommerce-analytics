
import pandas as pd
from pathlib import Path

# Define project paths
project_dir = Path(__file__).resolve().parent.parent
data_dir = project_dir / "data" / "raw"
report_dir = project_dir / "reports"

report_dir.mkdir(exist_ok=True)

# Load datasets
customers = pd.read_csv(
    data_dir / "olist_customers_dataset.csv"
)

orders = pd.read_csv(
    data_dir / "olist_orders_dataset.csv"
)

items = pd.read_csv(
    data_dir / "olist_order_items_dataset.csv"
)

payments = pd.read_csv(
    data_dir / "olist_order_payments_dataset.csv"
)

reviews = pd.read_csv(
    data_dir / "olist_order_reviews_dataset.csv"
)

products = pd.read_csv(
    data_dir / "olist_products_dataset.csv"
)

sellers = pd.read_csv(
    data_dir / "olist_sellers_dataset.csv"
)

categories = pd.read_csv(
    data_dir / "product_category_name_translation.csv"
)

key_results = []
relationship_results = []

# Function to validate candidate primary keys
def check_key(name, df, columns):

    duplicates = df.duplicated(subset=columns).sum()
    missing = df[columns].isna().any(axis=1).sum()

    valid = duplicates == 0 and missing == 0

    key_results.append({
        "Table": name,
        "Candidate Key": " + ".join(columns),
        "Total Rows": len(df),
        "Duplicate Keys": duplicates,
        "Missing Keys": missing,
        "Status": "PASS" if valid else "FAIL"
    })


# Validate primary keys
check_key("Customers", customers, ["customer_id"])
check_key("Orders", orders, ["order_id"])
check_key("Products", products, ["product_id"])
check_key("Sellers", sellers, ["seller_id"])

check_key(
    "Order Items",
    items,
    ["order_id", "order_item_id"]
)

check_key(
    "Payments",
    payments,
    ["order_id", "payment_sequential"]
)

check_key("Reviews", reviews, ["review_id"])

check_key(
    "Reviews Composite",
    reviews,
    ["review_id", "order_id"]
)

check_key(
    "Categories",
    categories,
    ["product_category_name"]
)


# Function to validate relationships
def check_relationship(
    name, child, child_col, parent, parent_col
):

    values = child[child_col].dropna()

    unmatched = (~values.isin(
        parent[parent_col]
    )).sum()

    relationship_results.append({
        "Relationship": name,
        "Non-Null Records": len(values),
        "Missing Foreign Keys": child[child_col].isna().sum(),
        "Unmatched Records": unmatched,
        "Status": "PASS" if unmatched == 0 else "FAIL"
    })


# Validate foreign key relationships
check_relationship(
    "Orders -> Customers",
    orders, "customer_id",
    customers, "customer_id"
)

check_relationship(
    "Items -> Orders",
    items, "order_id",
    orders, "order_id"
)

check_relationship(
    "Items -> Products",
    items, "product_id",
    products, "product_id"
)

check_relationship(
    "Items -> Sellers",
    items, "seller_id",
    sellers, "seller_id"
)

check_relationship(
    "Payments -> Orders",
    payments, "order_id",
    orders, "order_id"
)

check_relationship(
    "Reviews -> Orders",
    reviews, "order_id",
    orders, "order_id"
)

check_relationship(
    "Products -> Categories",
    products, "product_category_name",
    categories, "product_category_name"
)


# Investigate missing delivery dates
delivery_report = (
    orders.assign(
        missing_delivery_date=orders[
            "order_delivered_customer_date"
        ].isna()
    )
    .groupby("order_status")
    .agg(
        total_orders=("order_id", "count"),
        missing_delivery_dates=(
            "missing_delivery_date", "sum"
        )
    )
    .reset_index()
)

# Identify categories without translations
missing_translations = products.loc[
    products["product_category_name"].notna()
    & ~products["product_category_name"].isin(
        categories["product_category_name"]
    ),
    "product_category_name"
].value_counts().rename_axis(
    "Category"
).reset_index(name="Product Count")


# Convert validation results to DataFrames
key_df = pd.DataFrame(key_results)

relationship_df = pd.DataFrame(
    relationship_results
)

# Display results
print("\nPRIMARY KEY VALIDATION")
print("=" * 70)
print(key_df.to_string(index=False))

print("\nRELATIONSHIP VALIDATION")
print("=" * 70)
print(relationship_df.to_string(index=False))

print("\nDELIVERY DATE ANALYSIS")
print("=" * 70)
print(delivery_report.to_string(index=False))

print("\nMISSING CATEGORY TRANSLATIONS")
print("=" * 70)
print(missing_translations.to_string(index=False))


# Save all reports in one Excel workbook
with pd.ExcelWriter(
    report_dir / "data_validation_report.xlsx",
    engine="openpyxl"
) as writer:

    key_df.to_excel(
        writer,
        sheet_name="Primary Keys",
        index=False
    )

    relationship_df.to_excel(
        writer,
        sheet_name="Relationships",
        index=False
    )

    delivery_report.to_excel(
        writer,
        sheet_name="Delivery Analysis",
        index=False
    )

    missing_translations.to_excel(
        writer,
        sheet_name="Missing Translations",
        index=False
    )

print("\nData validation completed successfully!")
print("Report saved in:", report_dir)
