"""End-to-end test of train.py + promote.py + rollback.py against a TEMPORARY MLflow
(SQLite file in a temporary folder): no server needed, so it also runs in CI.

Run from the training folder:  python -m pytest -q
"""
import mlflow
import pytest
from mlflow import MlflowClient

import promote
import rollback
import train


@pytest.fixture(autouse=True)
def local_mlflow(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)                       # artifacts go to tmp_path/mlruns
    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    yield


def aliases(version):
    return MlflowClient().get_model_version(train.MODEL_NAME, version).aliases


def test_train_registers_a_challenger():
    version = train.main(["--model", "logreg"])
    assert version == 1
    assert "challenger" in aliases(1)


def test_first_good_model_becomes_champion():
    train.main(["--model", "logreg"])
    assert promote.main(["--min-accuracy", "0.9"]) == 0
    assert "champion" in aliases(1)


def test_worse_model_is_rejected_and_champion_kept():
    train.main(["--model", "logreg"])                 # accuracy 0.967
    promote.main([])
    train.main(["--model", "rf"])                     # accuracy 0.900 -> worse
    assert promote.main([]) == 1
    assert "champion" in aliases(1)
    tags = MlflowClient().get_model_version(train.MODEL_NAME, 2).tags
    assert tags["validation_status"] == "rejected"


def test_too_low_accuracy_is_rejected():
    train.main(["--model", "rf", "--n-estimators", "1", "--max-depth", "1"])
    assert promote.main(["--min-accuracy", "0.99"]) == 1


def test_rollback_restores_previous_champion():
    train.main(["--model", "rf"])                     # v1, 0.900
    promote.main([])
    train.main(["--model", "logreg"])                 # v2, 0.967 -> champion, v1 -> previous
    assert promote.main([]) == 0
    assert "champion" in aliases(2) and "previous" in aliases(1)
    assert rollback.main([]) == 0
    assert "champion" in aliases(1) and "previous" in aliases(2)
    tags = {v: MlflowClient().get_model_version(train.MODEL_NAME, v).tags["validation_status"] for v in (1, 2)}
    assert tags == {1: "approved", 2: "rolled_back"}


def test_reference_data_is_logged_with_the_run():
    version = train.main(["--model", "logreg"])
    run_id = MlflowClient().get_model_version(train.MODEL_NAME, version).run_id
    path = mlflow.artifacts.download_artifacts(run_id=run_id, artifact_path="reference/train.csv")
    lines = open(path, encoding="utf-8").read().splitlines()
    assert lines[0] == "sepal_length,sepal_width,petal_length,petal_width,label"
    assert len(lines) == 1 + 120

