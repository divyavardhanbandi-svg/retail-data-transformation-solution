# Retail Data Transformation Solution

A simple, extensible ETL (Extract → Clean → Transform → Load) pipeline for
retail sales data, built in Python with pandas.

It's designed as a **base/starter project** — swap in your real data source
and adjust the business rules in `config.py` to fit your use case.

## What it does

1. **Extract** — reads raw transaction data from CSV.
2. **Clean** — standardizes casing, parses inconsistent date formats,
   coerces numeric fields, removes duplicate/duplicate-ID rows, and
   quarantines rows that fail validation (missing fields, negative
   quantities, out-of-range prices, etc.) into `rejected_rows.csv` instead
   of silently dropping them.
3. **Transform** — derives business fields: `total_amount`, `price_band`
   (Low/Medium/High/Premium), `transaction_month`, `transaction_year`.
4. **Load** — writes the cleaned dataset plus aggregated reports
   (by category, by store, by month) and a JSON summary.

## Project structure

```
retail_data_transformation/
├── data/
│   ├── raw/                  # raw input CSVs live here
│   └── processed/            # cleaned output dataset
├── output/                   # aggregated reports + rejected rows
├── src/
│   ├── config.py             # paths + business rules (edit this first)
│   ├── generate_sample_data.py  # creates a realistic messy sample CSV
│   └── transform.py          # the ETL pipeline itself
├── requirements.txt
└── README.md
```

## Setup

```bash
pip install -r requirements.txt
```

## Usage

### 1. Generate sample data (optional — skip if you have real data)

```bash
cd src
python generate_sample_data.py
```

This creates `data/raw/raw_sales_data.csv` — a synthetic dataset with
realistic messiness (inconsistent casing, mixed date formats, missing
values, duplicates, and a few corrupt rows) so you can see the pipeline
handle real-world problems.

### 2. Run the pipeline

```bash
python transform.py
```

### 3. Use your own data

Drop your CSV into `data/raw/` and update `RAW_SALES_FILE` in
`src/config.py` to point to it. Your file needs at least these columns:

| column             | type              |
|---------------------|-------------------|
| transaction_id      | string (unique)   |
| store                | string            |
| category             | string            |
| product              | string            |
| quantity             | number            |
| unit_price           | number            |
| transaction_date     | date (any of `%Y-%m-%d`, `%m/%d/%Y`, `%d-%b-%Y`) |

Extra columns (e.g. `customer_email`) pass through untouched.

## Output

| file                              | description                              |
|-------------------------------------|-------------------------------------------|
| `data/processed/cleaned_sales_data.csv` | full cleaned + enriched transaction dataset |
| `output/sales_by_category.csv`      | revenue/transactions/AOV per category    |
| `output/sales_by_store.csv`         | revenue/transactions/AOV per store       |
| `output/sales_by_month.csv`         | revenue/transactions per month           |
| `output/rejected_rows.csv`          | rows that failed validation, for audit   |
| `output/summary_report.json`        | high-level KPIs (total revenue, top store, etc.) |

## Extending this base project

- **New data source**: replace `extract()` in `transform.py` with a DB
  query, API call, or Excel reader — everything downstream stays the same.
- **New business rules**: adjust `PRICE_BANDS`, `NULL_TOKENS`, or the
  quantity/price bounds in `config.py`.
- **New derived metrics**: add columns inside `transform()`.
- **New reports**: add aggregations inside `build_reports()`.
- **Scheduling**: wrap `run_pipeline()` in a cron job, Airflow DAG, or
  cloud function for production use.
