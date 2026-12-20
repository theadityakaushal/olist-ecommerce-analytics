
import pandas as pd
from pathlib import Path

# 1. Define project paths
project_dir = Path(__file__).resolve().parent.parent
data_dir = project_dir / "data" / "cleaned"
report_dir = project_dir / "reports"

# 2. Load cleaned datasets
orders = pd.read_csv(
    data_dir / "olist_orders_dataset_cleaned.csv"
)

customers = pd.read_csv(
    data_dir / "olist_customers_dataset_cleaned.csv"
)

items = pd.read_csv(
    data_dir / "olist_order_items_dataset_cleaned.csv"
)

payments = pd.read_csv(
    data_dir / "olist_order_payments_dataset_cleaned.csv"
)

# 3. Calculate order-wise item totals
item_summary = (
    items.groupby("order_id")
    .agg(
        total_items=("order_item_id", "count"),
        product_sales=("price", "sum"),
        freight_value=("freight_value", "sum")
    )
    .reset_index()
)

# 4. Calculate order-wise payment totals
payment_summary = (
    payments.groupby("order_id")
    .agg(
        total_payment=("payment_value", "sum")
    )
    .reset_index()
)

# 5. Merge orders with customers
df = orders.merge(
    customers,
    on="customer_id",
    how="left",
    validate="many_to_one"
)

# 6. Merge order items and payments
df = df.merge(
    item_summary,
    on="order_id",
    how="left",
    validate="one_to_one"
)

df = df.merge(
    payment_summary,
    on="order_id",
    how="left",
    validate="one_to_one"
)

# 7. Identify missing transaction records
df["has_item_records"] = df["total_items"].notna()
df["has_payment_records"] = df["total_payment"].notna()

df["total_items"] = df["total_items"].fillna(0).astype(int)

# 8. Convert timestamps into datetime
date_columns = [
    "order_purchase_timestamp",
    "order_delivered_customer_date",
    "order_estimated_delivery_date"
]

for column in date_columns:
    df[column] = pd.to_datetime(df[column])

# 9. Extract year and month
df["order_year"] = df[
    "order_purchase_timestamp"
].dt.year

df["order_month"] = df[
    "order_purchase_timestamp"
].dt.strftime("%Y-%m")

df["order_date"] = df[
    "order_purchase_timestamp"
].dt.normalize()

# 10. Calculate delivery duration
df["delivery_days"] = (
    df["order_delivered_customer_date"]
    - df["order_purchase_timestamp"]
).dt.total_seconds() / 86400

# 11. Classify delivery performance
valid_delivery = (
    df["order_status"].eq("delivered")
    & df["order_delivered_customer_date"].notna()
    & df["order_estimated_delivery_date"].notna()
)

df["delivery_performance"] = "Not Applicable"

df.loc[
    valid_delivery,
    "delivery_performance"
] = "On Time"

df.loc[
    valid_delivery
    & (
        df["order_delivered_customer_date"].dt.normalize()
        > df["order_estimated_delivery_date"].dt.normalize()
    ),
    "delivery_performance"
] = "Late"

# 12. Calculate delivered merchandise sales
df["delivered_sales"] = df["product_sales"].where(
    df["order_status"].eq("delivered"),
    0
)

# 13. Select analytical columns
final_df = df[[
    "order_id",
    "customer_unique_id",
    "order_status",
    "order_date",
    "order_year",
    "order_month",
    "customer_city",
    "customer_state",
    "total_items",
    "product_sales",
    "freight_value",
    "total_payment",
    "delivered_sales",
    "delivery_days",
    "delivery_performance",
    "has_item_records",
    "has_payment_records"
]].copy()

# 14. Validate final dataset
assert len(final_df) == len(orders)
assert final_df["order_id"].is_unique

# 15. Export Excel file
output_file = report_dir / "ecommerce_excel_analysis.xlsx"

final_df.to_excel(
    output_file,
    sheet_name="Order_Data",
    index=False
)

print("=" * 60)
print("EXCEL DATA PREPARATION COMPLETED")
print("=" * 60)

print("Total orders:", len(final_df))
print("Total columns:", len(final_df.columns))
print("Duplicate order IDs:",
      final_df["order_id"].duplicated().sum())

print("Orders without items:",
      (~final_df["has_item_records"]).sum())

print("Orders without payments:",
      (~final_df["has_payment_records"]).sum())

print("\nExcel file saved at:")
print(output_file)
