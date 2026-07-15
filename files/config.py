"""
Configuration for the Retail Data Transformation pipeline.
Centralizing paths and business constants here makes the pipeline easy
to point at new data sources or tweak business rules without touching
the transformation logic itself.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DATA_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DATA_DIR = BASE_DIR / "data" / "processed"
OUTPUT_DIR = BASE_DIR / "output"

RAW_SALES_FILE = RAW_DATA_DIR / "raw_sales_data.csv"
CLEANED_SALES_FILE = PROCESSED_DATA_DIR / "cleaned_sales_data.csv"
SUMMARY_REPORT_FILE = OUTPUT_DIR / "summary_report.json"
CATEGORY_REPORT_FILE = OUTPUT_DIR / "sales_by_category.csv"
STORE_REPORT_FILE = OUTPUT_DIR / "sales_by_store.csv"
MONTHLY_REPORT_FILE = OUTPUT_DIR / "sales_by_month.csv"
REJECTED_ROWS_FILE = OUTPUT_DIR / "rejected_rows.csv"

# ---------------------------------------------------------------------------
# Business rules / constants
# ---------------------------------------------------------------------------

# Columns required for a row to be considered valid downstream
REQUIRED_COLUMNS = [
    "transaction_id",
    "store",
    "category",
    "product",
    "quantity",
    "unit_price",
    "transaction_date",
]

# Price bands used to bucket transactions for reporting
PRICE_BANDS = [
    (0, 20, "Low"),
    (20, 100, "Medium"),
    (100, 500, "High"),
    (500, float("inf"), "Premium"),
]

# Values treated as "missing" when found in raw text columns
NULL_TOKENS = {"", "na", "n/a", "null", "none", "-", "unknown"}

# Valid range for sanity-checking unit price and quantity (used to flag
# obviously corrupt rows rather than silently keeping bad data)
MIN_QUANTITY = 1
MAX_QUANTITY = 10_000
MIN_UNIT_PRICE = 0.01
MAX_UNIT_PRICE = 100_000
