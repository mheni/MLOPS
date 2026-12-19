"""Iris dataset with a FIXED train/test split, shared by train.py and promote.py,
and loading of CSV datasets built from production data (prepare_data.py, Atelier 09).

The labels are the species NAMES ("setosa", ...): the model predicts names directly,
so the serving code needs no extra mapping file.
"""
import csv

import numpy as np
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]


def load_splits():
    """Return X_train, X_test, y_train, y_test (always the same split)."""
    iris = load_iris()
    labels = iris.target_names[iris.target]
    return train_test_split(iris.data, labels, test_size=0.2, random_state=42, stratify=labels)


def load_csv(path):
    """Read a CSV with the 4 FEATURES and a "label" column. Return X (array), y (array of names)."""
    with open(path, encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    X = np.array([[float(row[name]) for name in FEATURES] for row in rows])
    y = np.array([row["label"] for row in rows])
    return X, y
