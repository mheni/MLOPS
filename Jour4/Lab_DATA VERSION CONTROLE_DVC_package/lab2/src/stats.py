"""Stage 3 - stats: compute simple metrics to check the result.

Usage: python src/stats.py <features.csv> <metrics.json>
"""
import json
import sys
from pathlib import Path

import pandas as pd


def main(src, dst):
    df = pd.read_csv(src)
    metrics = {
        "n_rows": int(len(df)),
        "n_columns": int(df.shape[1]),
        "missing_values": int(df.isna().sum().sum()),
        "total_revenue": round(float(df["total_amount"].sum()), 2),
        "avg_order_value": round(float(df["total_amount"].mean()), 2),
        "high_value_orders": int(df["is_high_value"].sum()),
    }
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        json.dump(metrics, f, indent=2)
        f.write("\n")   # final newline: required by the end-of-file-fixer hook from Lab 1
    print(f"[stats] {metrics}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
