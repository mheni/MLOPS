"""Detailed drift report (HTML) with Evidently, from the data used by the drift monitor.

The monitor running in the cluster publishes two CSV files:
    /reference.csv  training data of the model in production
    /current.csv    last predictions received by the application
This script downloads them and builds an Evidently "Data Drift" report.

Usage:
    python monitoring/drift_report.py                        # DRIFT_URL, default http://localhost:30800
    python monitoring/drift_report.py --output report.html
"""
import argparse
import io
import os
import urllib.request

import pandas as pd
from evidently import DataDefinition, Dataset, Report
from evidently.presets import DataDriftPreset

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]


def download(url):
    with urllib.request.urlopen(url, timeout=15) as response:
        return pd.read_csv(io.StringIO(response.read().decode("utf-8")))


def main():
    parser = argparse.ArgumentParser(description="Evidently data drift report")
    parser.add_argument("--url", default=os.getenv("DRIFT_URL", "http://localhost:30800"))
    parser.add_argument("--output", default="drift_report.html")
    args = parser.parse_args()

    base = args.url.rstrip("/")
    reference = download(f"{base}/reference.csv")
    current = download(f"{base}/current.csv")[FEATURES + ["prediction"]]
    print(f"Reference: {len(reference)} rows | current window: {len(current)} rows")

    definition = DataDefinition(numerical_columns=FEATURES, categorical_columns=["prediction"])
    report = Report([DataDriftPreset()])
    snapshot = report.run(Dataset.from_pandas(current, data_definition=definition),
                          Dataset.from_pandas(reference, data_definition=definition))
    snapshot.save_html(args.output)

    for metric in snapshot.dict()["metrics"]:
        print(f"  {metric['metric_name']}: {metric['value']}")
    print(f"Report written to {os.path.abspath(args.output)}")


if __name__ == "__main__":
    main()
