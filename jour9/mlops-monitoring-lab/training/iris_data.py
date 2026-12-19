"""Iris dataset with a FIXED train/test split, shared by train.py and promote.py.

The labels are the species NAMES ("setosa", ...): the model predicts names directly,
so the serving code needs no extra mapping file.
"""
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]


def load_splits():
    """Return X_train, X_test, y_train, y_test (always the same split)."""
    iris = load_iris()
    labels = iris.target_names[iris.target]
    return train_test_split(iris.data, labels, test_size=0.2, random_state=42, stratify=labels)
