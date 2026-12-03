"""Unit tests of the pipeline logic (no Airflow needed).  Run: pytest -q tests/"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "airflow_home" / "dags"))
from ml_lab import movielens as ml  # noqa: E402


@pytest.fixture()
def fake_movielens(tmp_path):
    rng = np.random.default_rng(0)
    n = 3000
    ratings = pd.DataFrame({
        "userId": rng.integers(1, 61, n),
        "movieId": rng.integers(1, 101, n),
        "rating": rng.choice([0.5, 1, 2, 3, 3.5, 4, 4.5, 5], n),
        "timestamp": np.sort(rng.integers(900_000_000, 1_500_000_000, n)),
    })
    movies = pd.DataFrame({"movieId": range(1, 101), "title": [f"M{i}" for i in range(1, 101)],
                           "genres": "Drama"})
    ratings.to_csv(tmp_path / "ratings.csv", index=False)
    movies.to_csv(tmp_path / "movies.csv", index=False)
    return tmp_path


def test_validate_ok(fake_movielens):
    assert ml.validate_movielens(str(fake_movielens))["n_users"] > 0


def test_validate_rejects_bad_rating(fake_movielens):
    df = pd.read_csv(fake_movielens / "ratings.csv")
    df.loc[0, "rating"] = 9
    df.to_csv(fake_movielens / "ratings.csv", index=False)
    with pytest.raises(ValueError):
        ml.validate_movielens(str(fake_movielens))


def test_full_cycle(fake_movielens, tmp_path):
    prep = ml.prepare_dataset(str(fake_movielens), tmp_path / "proc", min_user_ratings=5)
    assert prep["n_train"] > prep["n_test"] > 0
    train_ts = pd.read_csv(prep["train_path"])["timestamp"].max()
    test_ts = pd.read_csv(prep["test_path"])["timestamp"].min()
    assert train_ts <= test_ts
    model = ml.train_bias_model(prep["train_path"], tmp_path / "m.json")
    metrics = ml.evaluate_model(model["model_path"], prep["test_path"])
    assert metrics["rmse"] > 0
    dst = ml.promote_model(model["model_path"], metrics, tmp_path / "prod")
    assert Path(dst).exists()


def test_should_promote():
    assert ml.should_promote({"rmse": 0.9, "baseline_rmse": 1.0}, 1.1)
    assert not ml.should_promote({"rmse": 1.2, "baseline_rmse": 1.3}, 1.1)
    assert not ml.should_promote({"rmse": 1.0, "baseline_rmse": 0.9}, 1.1)
