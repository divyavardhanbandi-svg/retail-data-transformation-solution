"""
transform.py

Core ETL pipeline for the Retail Data Transformation Solution.

Stages
------
1. EXTRACT  - load raw CSV data
2. CLEAN    - standardize text, parse dates, handle missing/invalid values,
              drop duplicates, quarantine unusable rows
3. TRANSFORM- derive business fields (total_amount, price_band, month),
              build aggregated reports
4. LOAD     - write cleaned dataset + reports to disk

Run directly:
    python src/transform.py
"""

from __future__ import annotations

import json
import logging
from datetime import datetime

import numpy as np
import pandas as pd

from config import (
    CATEGORY_REPORT_FILE,
    CLEANED_SALES_FILE,
    MAX_QUANTITY,
    MAX_UNIT_PRICE,
    MIN_QUANTITY,
    MIN_UNIT_PRICE,
    MONTHLY_REPORT_FILE,
    NULL_TOKENS,
    OUTPUT_DIR,
    PRICE_BANDS,
    PROCESSED_DATA_DIR,
    RAW_SALES_FILE,
    REJECTED_ROWS_FILE,
    REQUIRED_COLUMNS,
    STORE_REPORT_FILE,
    SUMMARY_REPORT_FILE,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("retail_etl")


# ---------------------------------------------------------------------------
# 1. EXTRACT
# ---------------------------------------------------------------------------
def extract(path=RAW_SALES_FILE) -> pd.DataFrame:
    log.info("Extracting raw data from %s", path)
    df = pd.read_csv(path, dtype=str)  # read everything as string first; we control typing during cleaning
    log.info("Loaded %d raw rows", len(df))
    return df


# ---------------------------------------------------------------------------
# 2. CLEAN
# ---------------------------------------------------------------------------
def _normalize_text(series: pd.Series) -> pd.Series:
    """Trim whitespace, collapse case inconsistencies, map null tokens to NaN."""
    cleaned = series.astype(str).str.strip()
    cleaned = cleaned.str.title()  # e.g. "ELECTRONICS" / "electronics" -> "Electronics"
    lowered = cleaned.str.lower()
    cleaned = cleaned.mask(lowered.isin(NULL_TOKENS), np.nan)
    return cleaned


def _parse_date(value):
    if pd.isna(value) or str(value).strip() == "":
        return pd.NaT
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(str(value).strip(), fmt)
        except ValueError:
            continue
    # last resort: let pandas try to infer it
    return pd.to_datetime(value, errors="coerce")


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (clean_df, rejected_df)."""
    log.info("Cleaning data...")
    df = df.copy()

    # --- normalize text columns ---
    for col in ["store", "category", "product"]:
        df[col] = _normalize_text(df[col])

    df["transaction_id"] = df["transaction_id"].astype(str).str.strip()
    df["transaction_id"] = df["transaction_id"].replace("", np.nan)

    # --- numeric coercion ---
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce")

    # --- date parsing (handles mixed formats) ---
    df["transaction_date"] = df["transaction_date"].apply(_parse_date)

    # --- drop exact duplicate rows ---
    before = len(df)
    df = df.drop_duplicates()
    log.info("Dropped %d exact duplicate rows", before - len(df))

    # --- drop duplicate transaction_ids (keep first occurrence) ---
    before = len(df)
    df = df.drop_duplicates(subset=["transaction_id"], keep="first")
    log.info("Dropped %d duplicate transaction_id rows", before - len(df))

    # --- validity mask ---
    valid_mask = (
        df["transaction_id"].notna()
        & df["store"].notna()
        & df["category"].notna()
        & df["product"].notna()
        & df["transaction_date"].notna()
        & df["quantity"].between(MIN_QUANTITY, MAX_QUANTITY)
        & df["unit_price"].between(MIN_UNIT_PRICE, MAX_UNIT_PRICE)
    )

    clean_df = df[valid_mask].reset_index(drop=True)
    rejected_df = df[~valid_mask].reset_index(drop=True)

    log.info("Clean rows: %d | Rejected rows: %d", len(clean_df), len(rejected_df))
    return clean_df, rejected_df


# ---------------------------------------------------------------------------
# 3. TRANSFORM
# ---------------------------------------------------------------------------
def _price_band(amount: float) -> str:
    for low, high, label in PRICE_BANDS:
        if low <= amount < high:
            return label
    return "Unknown"


def transform(df: pd.DataFrame) -> pd.DataFrame:
    log.info("Transforming data (derived fields)...")
    df = df.copy()

    df["total_amount"] = (df["quantity"] * df["unit_price"]).round(2)
    df["price_band"] = df["total_amount"].apply(_price_band)
    df["transaction_month"] = df["transaction_date"].dt.to_period("M").astype(str)
    df["transaction_year"] = df["transaction_date"].dt.year

    # reorder columns for readability
    ordered_cols = [
        "transaction_id", "transaction_date", "transaction_month", "transaction_year",
        "store", "category", "product", "quantity", "unit_price",
        "total_amount", "price_band",
    ]
    remaining = [c for c in df.columns if c not in ordered_cols]
    df = df[ordered_cols + remaining]
    return df


def build_reports(df: pd.DataFrame) -> dict:
    log.info("Building aggregated reports...")

    by_category = (
        df.groupby("category", as_index=False)
        .agg(total_revenue=("total_amount", "sum"),
             transactions=("transaction_id", "count"),
             avg_order_value=("total_amount", "mean"))
        .sort_values("total_revenue", ascending=False)
        .round(2)
    )

    by_store = (
        df.groupby("store", as_index=False)
        .agg(total_revenue=("total_amount", "sum"),
             transactions=("transaction_id", "count"),
             avg_order_value=("total_amount", "mean"))
        .sort_values("total_revenue", ascending=False)
        .round(2)
    )

    by_month = (
        df.groupby("transaction_month", as_index=False)
        .agg(total_revenue=("total_amount", "sum"),
             transactions=("transaction_id", "count"))
        .sort_values("transaction_month")
        .round(2)
    )

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_transactions": int(len(df)),
        "total_revenue": round(float(df["total_amount"].sum()), 2),
        "average_order_value": round(float(df["total_amount"].mean()), 2),
        "date_range": {
            "start": df["transaction_date"].min().strftime("%Y-%m-%d"),
            "end": df["transaction_date"].max().strftime("%Y-%m-%d"),
        },
        "top_category": by_category.iloc[0]["category"] if not by_category.empty else None,
        "top_store": by_store.iloc[0]["store"] if not by_store.empty else None,
        "stores": sorted(df["store"].unique().tolist()),
        "categories": sorted(df["category"].unique().tolist()),
    }

    return {
        "by_category": by_category,
        "by_store": by_store,
        "by_month": by_month,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# 4. LOAD
# ---------------------------------------------------------------------------
def load(clean_df: pd.DataFrame, rejected_df: pd.DataFrame, reports: dict) -> None:
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    clean_df.to_csv(CLEANED_SALES_FILE, index=False)
    log.info("Wrote cleaned data -> %s", CLEANED_SALES_FILE)

    rejected_df.to_csv(REJECTED_ROWS_FILE, index=False)
    log.info("Wrote rejected rows -> %s", REJECTED_ROWS_FILE)

    reports["by_category"].to_csv(CATEGORY_REPORT_FILE, index=False)
    reports["by_store"].to_csv(STORE_REPORT_FILE, index=False)
    reports["by_month"].to_csv(MONTHLY_REPORT_FILE, index=False)

    with open(SUMMARY_REPORT_FILE, "w") as f:
        json.dump(reports["summary"], f, indent=2)
    log.info("Wrote summary report -> %s", SUMMARY_REPORT_FILE)


# ---------------------------------------------------------------------------
# Pipeline entry point
# ---------------------------------------------------------------------------
def run_pipeline(raw_path=RAW_SALES_FILE) -> dict:
    raw_df = extract(raw_path)
    clean_df, rejected_df = clean(raw_df)
    transformed_df = transform(clean_df)
    reports = build_reports(transformed_df)
    load(transformed_df, rejected_df, reports)

    log.info("Pipeline complete.")
    log.info("Summary: %s", json.dumps(reports["summary"], indent=2))
    return reports


if __name__ == "__main__":
    run_pipeline()
