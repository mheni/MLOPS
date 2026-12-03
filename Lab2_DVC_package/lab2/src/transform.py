"""Stage 2 - transform: build the features used by an ML model.

Usage: python src/transform.py <clean.csv> <features.csv>
"""
import sys
from pathlib import Path

import pandas as pd

HIGH_VALUE_THRESHOLD = 500.0   # an order is "high value" above this amount


def main(src, dst):
    df = pd.read_csv(src, parse_dates=["order_date"])

    # (Re)compute the order amount: works for V1-V4, whether or not the column exists
    df["total_amount"] = (df["quantity"] * df["unit_price"]).round(2)
    df["order_month"] = df["order_date"].dt.strftime("%Y-%m")
    df["is_high_value"] = (df["total_amount"] >= HIGH_VALUE_THRESHOLD).astype(int)

    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dst, index=False, lineterminator="\n")
    print(f"[transform] {len(df)} rows, {df.shape[1]} columns written")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
