
import pandas as pd
from pathlib import Path

# ==========================================
# 1. DEFINE PROJECT PATHS
# ==========================================

project_dir = Path(__file__).resolve().parent.parent

raw_dir = project_dir / "data" / "raw"
clean_dir = project_dir / "data" / "cleaned"
report_dir = project_dir / "reports"

clean_dir.mkdir(parents=True, exist_ok=True)
report_dir.mkdir(exist_ok=True)

# ==========================================
# 2. LOAD ALL DATASETS
# ==========================================

datasets = {}

zip_columns = {
    "olist_customers_dataset": "customer_zip_code_prefix",
    "olist_sellers_dataset": "seller_zip_code_prefix",
    "olist_geolocation_dataset": "geolocation_zip_code_prefix"
}

for file in sorted(raw_dir.glob("*.csv")):

    zip_col = zip_columns.get(file.stem)

    dtype = {zip_col: "string"} if zip_col else None

    datasets[file.stem] = pd.read_csv(
        file,
        dtype=dtype
    )

if len(datasets) != 9:
    raise ValueError("Expected nine raw CSV files")

print("All nine datasets loaded successfully!")

# Record original dataset sizes
before_rows = {
    name: len(df)
    for name, df in datasets.items()
}

# ==========================================
# 3. REMOVE GEOLOCATION DUPLICATES
# ==========================================

geo = datasets["olist_geolocation_dataset"]

original_geo_rows = len(geo)

geo = geo.drop_duplicates().reset_index(drop=True)

datasets["olist_geolocation_dataset"] = geo

print("\nGeolocation cleaning:")
print("Original rows:", original_geo_rows)
print("Cleaned rows:", len(geo))
print("Duplicates removed:", original_geo_rows - len(geo))

# ==========================================
# 4. STANDARDIZE ZIP CODES
# ==========================================

for name, column in zip_columns.items():

    datasets[name][column] = (
        datasets[name][column]
        .astype("string")
        .str.strip()
        .str.zfill(5)
    )

    valid_zip = (
        datasets[name][column]
        .str.fullmatch(r"\d{5}")
        .fillna(False)
    )

    if not valid_zip.all():
        raise ValueError(f"Invalid ZIP codes in {name}")

print("\nZIP codes standardized successfully!")

# ==========================================
# 5. CONVERT DATE COLUMNS
# ==========================================

orders = datasets["olist_orders_dataset"]
items = datasets["olist_order_items_dataset"]
reviews = datasets["olist_order_reviews_dataset"]

order_date_columns = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date"
]

for column in order_date_columns:

    orders[column] = pd.to_datetime(
        orders[column],
        errors="raise"
    )

items["shipping_limit_date"] = pd.to_datetime(
    items["shipping_limit_date"],
    errors="raise"
)

review_date_columns = [
    "review_creation_date",
    "review_answer_timestamp"
]

for column in review_date_columns:

    reviews[column] = pd.to_datetime(
        reviews[column],
        errors="raise"
    )

print("Date columns converted successfully!")

# ==========================================
# 6. FLAG DELIVERY DATA QUALITY ISSUES
# ==========================================

orders["missing_delivered_date_flag"] = (
    (orders["order_status"] == "delivered")
    & orders["order_delivered_customer_date"].isna()
)

print(
    "\nDelivered orders with missing dates:",
    orders["missing_delivered_date_flag"].sum()
)

# ==========================================
# 7. ADD MISSING CATEGORY TRANSLATIONS
# ==========================================

categories = datasets[
    "product_category_name_translation"
]

additional_categories = pd.DataFrame({
    "product_category_name": [
        "portateis_cozinha_e_preparadores_de_alimentos",
        "pc_gamer"
    ],
    "product_category_name_english": [
        "portable_kitchen_and_food_preparation",
        "gaming_pc"
    ]
})

categories = pd.concat(
    [categories, additional_categories],
    ignore_index=True
).drop_duplicates(
    subset=["product_category_name"]
)

datasets[
    "product_category_name_translation"
] = categories

print("\nTotal category translations:", len(categories))

# ==========================================
# 8. ADD ENGLISH PRODUCT CATEGORIES
# ==========================================

products = datasets["olist_products_dataset"]

translation_map = categories.set_index(
    "product_category_name"
)["product_category_name_english"]

products["product_category_name_english"] = (
    products["product_category_name"]
    .map(translation_map)
    .fillna("Unknown")
)

# Preserve original Portuguese category column
print(
    "Products with unknown categories:",
    (
        products["product_category_name_english"]
        == "Unknown"
    ).sum()
)

# ==========================================
# 9. VALIDATE CLEANING RESULTS
# ==========================================

# Check composite review key
assert not reviews.duplicated(
    subset=["review_id", "order_id"]
).any(), "Duplicate composite review keys found"

# Check geolocation duplicates
assert not geo.duplicated().any(), (
    "Duplicate geolocation rows remain"
)

# Check category relationships
unmatched_categories = products.loc[
    products["product_category_name"].notna()
    & ~products["product_category_name"].isin(
        categories["product_category_name"]
    )
]

assert len(unmatched_categories) == 0, (
    "Unmatched product categories remain"
)

print("\nUnmatched product categories:", len(unmatched_categories))

# Ensure all transactional records are preserved
for name, df in datasets.items():

    if name not in [
        "olist_geolocation_dataset",
        "product_category_name_translation"
    ]:

        assert len(df) == before_rows[name], (
            f"Unexpected record loss in {name}"
        )

# ==========================================
# 10. SAVE CLEANED DATASETS
# ==========================================

cleaning_summary = []

for name, df in datasets.items():

    output_file = clean_dir / f"{name}_cleaned.csv"

    df.to_csv(
        output_file,
        index=False
    )

    cleaning_summary.append({
        "Dataset": name,
        "Original Rows": before_rows[name],
        "Cleaned Rows": len(df),
        "Rows Removed": max(
            before_rows[name] - len(df), 0
        ),
        "Rows Added": max(
            len(df) - before_rows[name], 0
        ),
        "Remaining Duplicate Rows": df.duplicated().sum()
    })

    print("Saved:", output_file.name)

# ==========================================
# 11. GENERATE CLEANING REPORT
# ==========================================

summary_df = pd.DataFrame(cleaning_summary)

summary_df.to_csv(
    report_dir / "data_cleaning_summary.csv",
    index=False
)

summary_df.to_excel(
    report_dir / "data_cleaning_summary.xlsx",
    index=False
)

print("\n" + "=" * 70)
print("FINAL DATA CLEANING SUMMARY")
print("=" * 70)

print(summary_df.to_string(index=False))

print("\nOriginal total rows:", sum(before_rows.values()))

print(
    "Cleaned total rows:",
    sum(len(df) for df in datasets.values())
)

print("\nData cleaning completed successfully!")
print("Cleaned datasets saved in:", clean_dir)
print("Cleaning reports saved in:", report_dir)
