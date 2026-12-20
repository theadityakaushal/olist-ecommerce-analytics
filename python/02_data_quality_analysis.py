
import pandas as pd
from pathlib import Path

# Define project paths
project_dir = Path(__file__).resolve().parent.parent
data_dir = project_dir / "data" / "raw"
report_dir = project_dir / "reports"

report_dir.mkdir(exist_ok=True)

column_summary = []
duplicate_summary = []

# Find all CSV files
csv_files = sorted(data_dir.glob("*.csv"))

if not csv_files:
    raise FileNotFoundError("No CSV files found")

for file in csv_files:

    df = pd.read_csv(file)

    print("\n" + "=" * 70)
    print("Dataset:", file.name)
    print("=" * 70)

    # Analyse every column
    for column in df.columns:

        missing = df[column].isnull().sum()

        missing_percentage = (
            missing / len(df) * 100
            if len(df) else 0
        )

        column_summary.append({
            "Dataset": file.name,
            "Column": column,
            "Data Type": str(df[column].dtype),
            "Total Records": len(df),
            "Missing Values": missing,
            "Missing Percentage": round(
                missing_percentage, 2
            ),
            "Unique Values": df[column].nunique(),
            "Non-Null Values": df[column].notna().sum()
        })

        if missing > 0:
            print(
                f"{column}: {missing} missing values "
                f"({missing_percentage:.2f}%)"
            )

    # Check duplicate rows
    duplicates = df.duplicated().sum()

    duplicate_summary.append({
        "Dataset": file.name,
        "Total Rows": len(df),
        "Duplicate Rows": duplicates,
        "Duplicate Percentage": round(
            duplicates / len(df) * 100, 2
        ) if len(df) else 0
    })

    print("Duplicate rows:", duplicates)

# Convert results into DataFrames
column_df = pd.DataFrame(column_summary)
duplicate_df = pd.DataFrame(duplicate_summary)

# Save individual CSV reports
column_df.to_csv(
    report_dir / "column_quality_report.csv",
    index=False
)

duplicate_df.to_csv(
    report_dir / "duplicate_report.csv",
    index=False
)

# Save combined Excel report
with pd.ExcelWriter(
    report_dir / "data_quality_report.xlsx",
    engine="openpyxl"
) as writer:

    column_df.to_excel(
        writer,
        sheet_name="Column Analysis",
        index=False
    )

    duplicate_df.to_excel(
        writer,
        sheet_name="Duplicate Analysis",
        index=False
    )

print("\n" + "=" * 70)
print("DUPLICATE SUMMARY")
print("=" * 70)

print(duplicate_df.to_string(index=False))

print("\nData quality analysis completed!")
print("Reports saved in:", report_dir)
