"""End-to-end ML pipeline on the Iris dataset.

Steps: load data -> feature engineering -> split -> train (scaler + random forest)
       -> evaluate -> quality gate -> save model, metrics and report in artifacts/.

Usage: python ml_pipeline.py
"""
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

DATA_URL = "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/iris.csv"
ARTIFACTS_DIR = Path("artifacts")
MIN_ACCURACY = 0.85          # quality gate: the pipeline fails below this value
RANDOM_STATE = 42


def load_data() -> pd.DataFrame:
    """Load Iris from the seaborn-data CSV; fall back to scikit-learn if offline."""
    try:
        return pd.read_csv(DATA_URL)
    except Exception as exc:  # network error, proxy, GitHub outage...
        print(f"[load_data] URL unavailable ({exc.__class__.__name__}); using sklearn's copy")
        iris = load_iris(as_frame=True)
        df = iris.frame.drop(columns="target")
        df.columns = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
        df["species"] = iris.target_names[iris.target]
        return df


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Row-wise feature engineering: safe to apply BEFORE the train/test split."""
    df = df.copy()
    df["sepal_area"] = df["sepal_length"] * df["sepal_width"]
    df["petal_area"] = df["petal_length"] * df["petal_width"]
    return df


def build_pipeline() -> Pipeline:
    """Scaling lives INSIDE the pipeline: it is fitted on the training data only."""
    return Pipeline(steps=[
        ("scaler", StandardScaler()),
        ("classifier", RandomForestClassifier(n_estimators=100, random_state=RANDOM_STATE)),
    ])


def main() -> int:
    data = add_features(load_data())
    X = data.drop(columns="species")
    y = data["species"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )

    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    report = classification_report(y_test, y_pred)
    print(f"Model accuracy: {accuracy:.3f}")
    print(report)

    ARTIFACTS_DIR.mkdir(exist_ok=True)
    joblib.dump(pipeline, ARTIFACTS_DIR / "model.pkl")
    (ARTIFACTS_DIR / "metrics.json").write_text(
        json.dumps({"accuracy": round(float(accuracy), 4), "n_train": len(X_train),
                    "n_test": len(X_test), "min_accuracy": MIN_ACCURACY}, indent=2) + "\n",
        encoding="utf-8",
    )
    (ARTIFACTS_DIR / "classification_report.txt").write_text(report, encoding="utf-8")

    if accuracy < MIN_ACCURACY:
        print(f"QUALITY GATE FAILED: accuracy {accuracy:.3f} < {MIN_ACCURACY}")
        return 1
    print("Quality gate passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
