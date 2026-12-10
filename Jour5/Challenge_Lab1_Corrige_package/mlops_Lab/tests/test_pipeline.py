"""Fast tests that do not need Internet access.  Run: python -m pytest -q"""
import pandas as pd
from sklearn.datasets import load_iris

import ml_pipeline as mp


def make_df() -> pd.DataFrame:
    iris = load_iris(as_frame=True)
    df = iris.frame.drop(columns="target")
    df.columns = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
    df["species"] = iris.target_names[iris.target]
    return df


def test_add_features_creates_areas():
    df = mp.add_features(make_df())
    assert {"sepal_area", "petal_area"} <= set(df.columns)
    assert (df["petal_area"] == df["petal_length"] * df["petal_width"]).all()


def test_pipeline_has_scaler_before_classifier():
    names = [name for name, _ in mp.build_pipeline().steps]
    assert names == ["scaler", "classifier"]


def test_pipeline_reaches_quality_gate():
    from sklearn.metrics import accuracy_score
    from sklearn.model_selection import train_test_split

    df = mp.add_features(make_df())
    X, y = df.drop(columns="species"), df["species"]
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    model = mp.build_pipeline().fit(X_tr, y_tr)
    assert accuracy_score(y_te, model.predict(X_te)) >= mp.MIN_ACCURACY
