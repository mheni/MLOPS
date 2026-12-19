"""Build the retraining dataset from LABELLED production data (Atelier 09).

1. download the most recent labelled predictions from the application (GET /api/labelled);
2. check that there is enough data (rows, rows per class);
3. split them into data/train.csv and data/holdout.csv (stratified, fixed seed).

Usage:
    python prepare_data.py --window 200 --min-rows 100 --min-per-class 15
Environment: APP_URL (default http://localhost:30080).
Exit code 1 if the data is not sufficient: a pipeline that runs this script stops there.
"""
import argparse
import csv
import io
import os
import sys
import urllib.request
from collections import Counter
from pathlib import Path

from sklearn.model_selection import train_test_split

from iris_data import FEATURES

CLASSES = ["setosa", "versicolor", "virginica"]


def download(app_url, window):
    url = f"{app_url.rstrip('/')}/api/labelled?limit={window}"
    with urllib.request.urlopen(url, timeout=30) as response:
        return list(csv.DictReader(io.StringIO(response.read().decode("utf-8"))))


def check(rows, min_rows, min_per_class):
    """Return the list of problems (empty list = the data is sufficient)."""
    counts = Counter(row["label"] for row in rows)
    problems = []
    if len(rows) < min_rows:
        problems.append(f"{len(rows)} labelled rows < minimum {min_rows}")
    for name in CLASSES:
        if counts[name] < min_per_class:
            problems.append(f"class {name}: {counts[name]} rows < minimum {min_per_class}")
    return problems


def split(rows, holdout, seed=42):
    labels = [row["label"] for row in rows]
    return train_test_split(rows, test_size=holdout, random_state=seed, stratify=labels)


def write(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(FEATURES + ["label"])
        for row in rows:
            writer.writerow([row[name] for name in FEATURES] + [row["label"]])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build train/holdout CSV from labelled production data")
    parser.add_argument("--app-url", default=os.getenv("APP_URL", "http://localhost:30080"))
    parser.add_argument("--window", type=int, default=200, help="most recent labelled rows to use")
    parser.add_argument("--min-rows", type=int, default=100)
    parser.add_argument("--min-per-class", type=int, default=15)
    parser.add_argument("--holdout", type=float, default=0.3, help="share kept for evaluation")
    parser.add_argument("--out", default="data")
    args = parser.parse_args(argv)

    rows = download(args.app_url, args.window)
    counts = Counter(row["label"] for row in rows)
    print(f"Downloaded {len(rows)} labelled rows from {args.app_url}: {dict(counts)}")
    problems = check(rows, args.min_rows, args.min_per_class)
    if problems:
        print("NOT ENOUGH LABELLED DATA: " + "; ".join(problems))
        return 1

    train, holdout = split(rows, args.holdout)
    out = Path(args.out)
    write(train, out / "train.csv")
    write(holdout, out / "holdout.csv")
    print(f"Wrote {out / 'train.csv'} ({len(train)} rows) and {out / 'holdout.csv'} ({len(holdout)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
