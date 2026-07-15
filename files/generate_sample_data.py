"""
generate_sample_data.py

Generates a synthetic, deliberately messy raw retail sales CSV so the
transformation pipeline has something realistic to work with:
  - inconsistent text casing
  - duplicate transactions
  - missing values
  - inconsistent date formats
  - a few corrupt / out-of-range rows

Run directly to (re)create data/raw/raw_sales_data.csv:
    python src/generate_sample_data.py
"""

import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from config import RAW_DATA_DIR, RAW_SALES_FILE

random.seed(42)
np.random.seed(42)

STORES = ["Downtown", "Westfield Mall", "Airport Kiosk", "Riverside", "Uptown Plaza"]
CATEGORIES = {
    "Electronics": ["Wireless Earbuds", "Bluetooth Speaker", "Phone Charger", "Smart Watch"],
    "Apparel": ["T-Shirt", "Denim Jacket", "Running Shoes", "Wool Scarf"],
    "Home & Kitchen": ["Coffee Maker", "Blender", "Cutting Board", "Table Lamp"],
    "Beauty": ["Face Moisturizer", "Shampoo", "Lipstick", "Perfume"],
    "Groceries": ["Olive Oil", "Coffee Beans", "Pasta", "Granola Bars"],
}
BASE_PRICES = {
    "Wireless Earbuds": 59.99, "Bluetooth Speaker": 39.99, "Phone Charger": 14.99,
    "Smart Watch": 129.99, "T-Shirt": 19.99, "Denim Jacket": 79.99,
    "Running Shoes": 89.99, "Wool Scarf": 24.99, "Coffee Maker": 49.99,
    "Blender": 34.99, "Cutting Board": 15.99, "Table Lamp": 44.99,
    "Face Moisturizer": 22.99, "Shampoo": 9.99, "Lipstick": 18.99,
    "Perfume": 64.99, "Olive Oil": 12.99, "Coffee Beans": 11.99,
    "Pasta": 3.99, "Granola Bars": 5.99,
}

DATE_FORMATS = ["%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y"]


def random_date():
    start = datetime(2025, 1, 1)
    end = datetime(2025, 12, 31)
    dt = start + timedelta(days=random.randint(0, (end - start).days))
    return dt.strftime(random.choice(DATE_FORMATS))


def messy_case(text: str) -> str:
    """Randomly mangle casing to simulate inconsistent source systems."""
    roll = random.random()
    if roll < 0.3:
        return text.upper()
    if roll < 0.6:
        return text.lower()
    return text


def generate_rows(n=1000):
    rows = []
    for i in range(1, n + 1):
        category = random.choice(list(CATEGORIES.keys()))
        product = random.choice(CATEGORIES[category])
        base_price = BASE_PRICES[product]
        unit_price = round(base_price * random.uniform(0.9, 1.1), 2)
        quantity = random.randint(1, 6)
        store = random.choice(STORES)

        row = {
            "transaction_id": f"TXN{i:05d}",
            "store": messy_case(store),
            "category": messy_case(category),
            "product": messy_case(product),
            "quantity": quantity,
            "unit_price": unit_price,
            "transaction_date": random_date(),
            "customer_email": f"customer{i}@example.com" if random.random() > 0.05 else "",
        }
        rows.append(row)

    df = pd.DataFrame(rows)

    # Inject missing values
    for col in ["store", "category", "unit_price", "quantity"]:
        idx = df.sample(frac=0.02, random_state=random.randint(0, 9999)).index
        df.loc[idx, col] = np.nan

    # Inject a handful of "null token" strings instead of real NaN
    idx = df.sample(frac=0.01, random_state=1).index
    df.loc[idx, "store"] = "N/A"

    # Inject duplicate rows
    dup_rows = df.sample(frac=0.03, random_state=2)
    df = pd.concat([df, dup_rows], ignore_index=True)

    # Inject a few corrupt rows (negative quantity, absurd price)
    corrupt_idx = df.sample(n=5, random_state=3).index
    df.loc[corrupt_idx[0], "quantity"] = -3
    df.loc[corrupt_idx[1], "unit_price"] = -19.99
    df.loc[corrupt_idx[2], "unit_price"] = 999999
    df.loc[corrupt_idx[3], "quantity"] = 0
    df.loc[corrupt_idx[4], "transaction_id"] = ""

    df = df.sample(frac=1, random_state=7).reset_index(drop=True)  # shuffle
    return df


if __name__ == "__main__":
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    df = generate_rows(1000)
    df.to_csv(RAW_SALES_FILE, index=False)
    print(f"Generated {len(df)} raw rows -> {RAW_SALES_FILE}")
