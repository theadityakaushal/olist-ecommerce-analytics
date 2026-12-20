
import csv
import psycopg

from pathlib import Path
from psycopg import sql
from getpass import getpass
from decimal import Decimal

# ==========================================
# 1. DEFINE PROJECT PATHS
# ==========================================

project_dir = Path(__file__).resolve().parent.parent
data_dir = project_dir / "data" / "cleaned"

# ==========================================
# 2. DATABASE CONNECTION SETTINGS
# ==========================================

DB_HOST = "localhost"
DB_PORT = 5432
DB_NAME = "ecommerce_analytics"
DB_USER = "postgres"

DB_PASSWORD = getpass(
    "Enter PostgreSQL password (Enter if none): "
)

# ==========================================
# 3. DEFINE IMPORT ORDER
# ==========================================

tables = {
    "category_translation":
        "product_category_name_translation_cleaned.csv",

    "customers":
        "olist_customers_dataset_cleaned.csv",

    "sellers":
        "olist_sellers_dataset_cleaned.csv",

    "products":
        "olist_products_dataset_cleaned.csv",

    "orders":
        "olist_orders_dataset_cleaned.csv",

    "order_items":
        "olist_order_items_dataset_cleaned.csv",

    "payments":
        "olist_order_payments_dataset_cleaned.csv",

    "reviews":
        "olist_order_reviews_dataset_cleaned.csv",

    "geolocation":
        "olist_geolocation_dataset_cleaned.csv"
}

expected_counts = {
    "category_translation": 73,
    "customers": 99441,
    "sellers": 3095,
    "products": 32951,
    "orders": 99441,
    "order_items": 112650,
    "payments": 103886,
    "reviews": 99224,
    "geolocation": 738332
}

# ==========================================
# 4. HANDLE INTEGER AND NULL VALUES
# ==========================================

integer_columns = {
    "product_name_lenght",
    "product_description_lenght",
    "product_photos_qty",
    "order_item_id",
    "payment_sequential",
    "payment_installments",
    "review_score"
}

def convert_value(column, value):

    # Convert empty CSV values to SQL NULL
    if value == "":
        return None

    # Convert values such as 40.0 to integer 40
    if column in integer_columns:

        number = Decimal(value)

        if number != number.to_integral_value():
            raise ValueError(
                f"Invalid integer in {column}: {value}"
            )

        return int(number)

    return value


# ==========================================
# 5. CHECK THAT ALL FILES EXIST
# ==========================================

for filename in tables.values():

    file_path = data_dir / filename

    if not file_path.is_file():
        raise FileNotFoundError(file_path)


# ==========================================
# 6. CONNECT AND IMPORT DATA
# ==========================================

print("\nConnecting to PostgreSQL...")

import_results = []

with psycopg.connect(
    host=DB_HOST,
    port=DB_PORT,
    dbname=DB_NAME,
    user=DB_USER,
    password=DB_PASSWORD,
    connect_timeout=10
) as conn:

    with conn.cursor() as cur:

        cur.execute("SELECT current_database();")

        database_name = cur.fetchone()[0]

        if database_name != DB_NAME:
            raise RuntimeError("Wrong database selected")

        print("Connected successfully!")
        print("Database:", database_name)

        # Prevent accidental duplicate imports
        for table_name in tables:

            cur.execute(
                sql.SQL(
                    "SELECT EXISTS (SELECT 1 FROM {})"
                ).format(
                    sql.Identifier("public", table_name)
                )
            )

            if cur.fetchone()[0]:
                raise RuntimeError(
                    f"{table_name} already contains data. "
                    "Import stopped to prevent duplicates."
                )

        # Import tables in dependency order
        for table_name, filename in tables.items():

            file_path = data_dir / filename

            print("\nImporting:", table_name)

            rows_loaded = 0

            with file_path.open(
                "r",
                encoding="utf-8-sig",
                newline=""
            ) as file:

                reader = csv.reader(file)
                columns = next(reader)

                # Construct PostgreSQL COPY statement
                copy_query = sql.SQL(
                    "COPY {} ({}) FROM STDIN"
                ).format(
                    sql.Identifier("public", table_name),
                    sql.SQL(", ").join(
                        sql.Identifier(col)
                        for col in columns
                    )
                )

                # Bulk import records
                with cur.copy(copy_query) as copy:

                    for row in reader:

                        if len(row) != len(columns):
                            raise ValueError(
                                f"Invalid row in {filename}"
                            )

                        clean_row = [
                            convert_value(column, value)
                            for column, value
                            in zip(columns, row)
                        ]

                        copy.write_row(clean_row)

                        rows_loaded += 1

            # Verify imported database records
            cur.execute(
                sql.SQL(
                    "SELECT COUNT(*) FROM {}"
                ).format(
                    sql.Identifier("public", table_name)
                )
            )

            actual_count = cur.fetchone()[0]
            expected_count = expected_counts[table_name]

            if actual_count != expected_count:
                raise ValueError(
                    f"Row count mismatch in {table_name}: "
                    f"Expected {expected_count}, "
                    f"Found {actual_count}"
                )

            import_results.append(
                (table_name, actual_count)
            )

            print("Rows imported:", rows_loaded)
            print("Database rows:", actual_count)
            print("Validation: PASS")

# The connection commits automatically
# when the block finishes successfully.

# ==========================================
# 7. DISPLAY FINAL IMPORT SUMMARY
# ==========================================

print("\n" + "=" * 60)
print("DATABASE IMPORT SUMMARY")
print("=" * 60)

for table_name, count in import_results:

    print(f"{table_name:<25} {count:>10,}")

total_records = sum(
    count for _, count in import_results
)

print("-" * 60)
print("Total tables:", len(import_results))
print("Total records:", f"{total_records:,}")
print("\nDatabase import completed successfully!")
