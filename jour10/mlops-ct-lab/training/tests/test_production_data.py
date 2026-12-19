"""Retraining on labelled production data: dataset checks, split, train on CSV,
quality gate on RECENT data. Temporary MLflow (SQLite), no server needed."""
import csv
import random
from pathlib import Path

import mlflow
import pytest
from mlflow import MlflowClient

import prepare_data
import promote
import train

IRIS = Path(__file__).resolve().parents[2] / "tests" / "iris.csv"


@pytest.fixture(autouse=True)
def local_mlflow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)


def production_rows(n=200, shift=True, seed=0):
    """Labelled 'new supplier' flowers: petals +1.2 / +0.5 cm, same species."""
    rng = random.Random(seed)
    flowers = list(csv.DictReader(open(IRIS, encoding="utf-8")))
    rows = []
    for _ in range(n):
        flower = rng.choice(flowers)
        row = {name: float(flower[name]) + rng.gauss(0, 0.05) for name in prepare_data.FEATURES}
        if shift:
            row["petal_length"] += 1.2
            row["petal_width"] += 0.5
        rows.append({**{k: f"{v:.1f}" for k, v in row.items()}, "label": flower["species"]})
    return rows


def test_check_detects_missing_data():
    rows = production_rows(60)
    problems = prepare_data.check(rows, min_rows=100, min_per_class=15)
    assert any("< minimum 100" in problem for problem in problems)
    assert prepare_data.check(production_rows(200), 100, 15) == []


def test_check_detects_missing_class():
    rows = [row for row in production_rows(300) if row["label"] != "setosa"]
    assert any("class setosa" in problem for problem in prepare_data.check(rows, 100, 15))


def test_split_is_stratified_and_reproducible(tmp_path):
    rows = production_rows(200)
    train_rows, holdout_rows = prepare_data.split(rows, 0.3)
    assert len(train_rows) == 140 and len(holdout_rows) == 60
    assert prepare_data.split(rows, 0.3)[1] == holdout_rows
    prepare_data.write(holdout_rows, tmp_path / "data" / "holdout.csv")
    header = (tmp_path / "data" / "holdout.csv").read_text().splitlines()[0]
    assert header == "sepal_length,sepal_width,petal_length,petal_width,label"


def test_retrained_model_replaces_the_champion_on_drifted_data(tmp_path):
    train.main(["--model", "logreg"])                           # v1: original Iris data
    assert promote.main([]) == 0
    train_rows, holdout_rows = prepare_data.split(production_rows(200), 0.3)
    prepare_data.write(train_rows, tmp_path / "data" / "train.csv")
    prepare_data.write(holdout_rows, tmp_path / "data" / "holdout.csv")
    version = train.main(["--model", "logreg", "--train-csv", "data/train.csv", "--holdout-csv", "data/holdout.csv"])
    assert version == 2
    assert promote.main(["--holdout-csv", "data/holdout.csv"]) == 0   # v2 beats v1 on recent data
    client = MlflowClient()
    assert "champion" in client.get_model_version(train.MODEL_NAME, 2).aliases
    run = client.get_run(client.get_model_version(train.MODEL_NAME, 2).run_id)
    assert run.data.params["data_source"] == "production"
    assert run.data.params["train_rows"] == "140"


def test_train_csv_requires_holdout_csv():
    with pytest.raises(SystemExit):
        train.main(["--train-csv", "data/train.csv"])
