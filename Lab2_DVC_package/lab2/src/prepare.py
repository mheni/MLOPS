"""Stage 1 - prepare: clean the raw sales data.

Usage: python src/prepare.py <input.csv> <output.csv>
"""
import sys
from pathlib import Path

import pandas as pd


def main(src, dst):
    df = pd.read_csv(src)
    n_raw = len(df)

    # Remove exact duplicate rows
    df = df.drop_duplicates()

    # Strip spaces in text columns
    for col in ["customer_id", "product", "category", "country"]:
        df[col] = df[col].astype(str).str.strip()

    # Drop rows where quantity or price is missing
    df = df.dropna(subset=["quantity", "unit_price"])
    df["quantity"] = df["quantity"].astype(int)

    # Parse dates and drop invalid ones
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_date"])

    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dst, index=False, lineterminator="\n")
    print(f"[prepare] {n_raw} rows in -> {len(df)} rows out ({n_raw - len(df)} removed)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
