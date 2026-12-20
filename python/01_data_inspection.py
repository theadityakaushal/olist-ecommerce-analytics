
import pandas as pd
from pathlib import Path

# Define project paths
project_dir = Path(__file__).resolve().parent.parent
data_dir = project_dir / "data" / "raw"
report_dir = project_dir / "reports"

# Create reports folder if it does not exist
report_dir.mkdir(exist_ok=True)

# Find all CSV files
csv_files = sorted(data_dir.glob("*.csv"))

# Store dataset summaries
summary = []

print("=" * 70)
print("E-COMMERCE DATA INSPECTION")
print("=" * 70)

print("Total CSV files found:", len(csv_files))

if not csv_files:
    raise FileNotFoundError("No CSV files found in data/raw")

for file in csv_files:

    # Load dataset
    df = pd.read_csv(file)

    rows, columns = df.shape
    missing = df.isnull().sum().sum()
    duplicates = df.duplicated().sum()

    missing_percentage = (
        missing / (rows * columns) * 100
        if rows * columns else 0
    )

    print("\n" + "=" * 70)
    print("Dataset:", file.name)
    print("=" * 70)

    print("Total rows:", rows)
    print("Total columns:", columns)
    print("Missing values:", missing)
    print("Duplicate rows:", duplicates)

    print("\nColumn Names:")
    print(df.columns.tolist())

    print("\nData Types:")
    print(df.dtypes)

    print("\nMissing Values per Column:")
    print(df.isnull().sum())

    print("\nFirst 5 Records:")
    print(df.head())

    # Store summary
    summary.append({
        "Dataset": file.name,
        "Rows": rows,
        "Columns": columns,
        "Missing Values": missing,
        "Missing Percentage": round(missing_percentage, 2),
        "Duplicate Rows": duplicates
    })

# Create summary report
summary_df = pd.DataFrame(summary)

print("\n" + "=" * 70)
print("FINAL DATASET SUMMARY")
print("=" * 70)

print(summary_df.to_string(index=False))

# Save summary as CSV and Excel
summary_df.to_csv(
    report_dir / "data_inspection_summary.csv",
    index=False
)

summary_df.to_excel(
    report_dir / "data_inspection_summary.xlsx",
    index=False
)

print("\nData inspection completed successfully!")
print("Reports saved in:", report_dir)
