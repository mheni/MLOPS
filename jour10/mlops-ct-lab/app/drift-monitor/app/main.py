"""Drift monitor: compares the recent production inputs with the training data of the
model in production, and publishes the result for Prometheus.

Every DRIFT_INTERVAL_SECONDS:
  1. ask the MLflow registry which version is "champion" and, if it changed, download
     the training data stored with its run (artifact reference/train.csv);
  2. read the last DRIFT_WINDOW_SIZE predictions from the application database;
  3. compute the drift (app/drift.py) and update the gauges.

Endpoints:  /health  /metrics  /drift (JSON)  /reference.csv  /current.csv
"""
import csv
import io
import os
import threading
import time
from contextlib import asynccontextmanager

import mlflow
from fastapi import FastAPI, Response
from mlflow import MlflowClient
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest
from sqlalchemy import create_engine, text

from app.drift import CLASSES, FEATURES, compute_drift

MODEL_NAME = os.getenv("MODEL_NAME", "iris-classifier")
MODEL_ALIAS = os.getenv("MODEL_ALIAS", "champion")
WINDOW_SIZE = int(os.getenv("DRIFT_WINDOW_SIZE", "100"))
MIN_SAMPLES = int(os.getenv("DRIFT_MIN_SAMPLES", "30"))
INTERVAL = float(os.getenv("DRIFT_INTERVAL_SECONDS", "30"))
P_THRESHOLD = float(os.getenv("DRIFT_P_VALUE_THRESHOLD", "0.05"))
SHARE_THRESHOLD = float(os.getenv("DRIFT_SHARE_THRESHOLD", "0.5"))

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)

# --- Prometheus metrics ---
FEATURE_P_VALUE = Gauge("iris_drift_feature_p_value", "Kolmogorov-Smirnov p-value (drift if < threshold)", ["feature"])
FEATURE_PSI = Gauge("iris_drift_feature_psi", "Population Stability Index of the feature", ["feature"])
FEATURE_DRIFTED = Gauge("iris_drift_feature_drifted", "1 if the feature has drifted, else 0", ["feature"])
FEATURE_MEAN = Gauge("iris_drift_feature_mean", "Mean of the feature", ["feature", "dataset"])
DRIFT_SHARE = Gauge("iris_drift_share", "Share of drifted features (0 to 1)")
DRIFT_DETECTED = Gauge("iris_drift_detected", "1 if the dataset has drifted (share >= threshold), else 0")
PREDICTION_P_VALUE = Gauge("iris_prediction_drift_p_value", "Chi-square p-value of the predicted classes")
CLASS_SHARE = Gauge("iris_prediction_class_share", "Share of each class", ["prediction", "dataset"])
MEAN_CONFIDENCE = Gauge("iris_drift_mean_confidence", "Mean confidence of the predictions in the window")
WINDOW = Gauge("iris_drift_window_size", "Number of predictions in the analysed window")
LAST_RUN = Gauge("iris_drift_last_run_timestamp_seconds", "Unix time of the last successful computation")
REFERENCE_INFO = Gauge("iris_drift_reference_info", "Model version whose training data is the reference",
                       ["model_version"])
RUNS = Counter("iris_drift_runs_total", "Drift computations", ["result"])

state = {"reference": None, "reference_version": None, "rows": [], "result": None, "error": None}
lock = threading.Lock()


def load_reference():
    """Download the training data of the current champion (only when the champion changes)."""
    version = MlflowClient().get_model_version_by_alias(MODEL_NAME, MODEL_ALIAS)
    if state["reference_version"] == version.version:
        return
    path = mlflow.artifacts.download_artifacts(run_id=version.run_id, artifact_path="reference/train.csv")
    with open(path, encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    reference = {"features": {name: [float(row[name]) for row in rows] for name in FEATURES},
                 "labels": [row["label"] for row in rows]}
    with lock:
        state["reference"], state["reference_version"] = reference, version.version
    REFERENCE_INFO.clear()
    REFERENCE_INFO.labels(str(version.version)).set(1)
    for name in FEATURES:
        values = reference["features"][name]
        FEATURE_MEAN.labels(name, "reference").set(sum(values) / len(values))
    print(f"[drift] reference = training data of {MODEL_NAME} version {version.version} ({len(rows)} rows)",
          flush=True)


def load_window():
    query = text("SELECT sepal_length, sepal_width, petal_length, petal_width, prediction, confidence "
                 "FROM predictions ORDER BY id DESC LIMIT :n")
    with engine.connect() as connection:
        return [dict(row._mapping) for row in connection.execute(query, {"n": WINDOW_SIZE})]


def run_once():
    load_reference()
    rows = load_window()
    WINDOW.set(len(rows))
    if len(rows) < MIN_SAMPLES:
        RUNS.labels("insufficient_data").inc()
        return
    current = {"features": {name: [row[name] for row in rows] for name in FEATURES},
               "predictions": [row["prediction"] for row in rows],
               "confidences": [row["confidence"] for row in rows]}
    result = compute_drift(state["reference"], current, P_THRESHOLD, SHARE_THRESHOLD)

    for name, values in result["features"].items():
        FEATURE_P_VALUE.labels(name).set(values["p_value"])
        FEATURE_PSI.labels(name).set(values["psi"])
        FEATURE_DRIFTED.labels(name).set(int(values["drifted"]))
        FEATURE_MEAN.labels(name, "current").set(values["current_mean"])
    DRIFT_SHARE.set(result["drift_share"])
    DRIFT_DETECTED.set(int(result["dataset_drift"]))
    PREDICTION_P_VALUE.set(result["prediction"]["p_value"])
    for name in CLASSES:
        CLASS_SHARE.labels(name, "current").set(result["prediction"]["current_share"][name])
        CLASS_SHARE.labels(name, "reference").set(result["prediction"]["reference_share"][name])
    MEAN_CONFIDENCE.set(result["mean_confidence"])
    LAST_RUN.set_to_current_time()
    RUNS.labels("ok").inc()
    with lock:
        state["rows"], state["result"], state["error"] = rows, result, None


def loop():
    while True:
        try:
            run_once()
        except Exception as exc:  # MLflow or database not reachable, no champion yet...
            RUNS.labels("error").inc()
            with lock:
                state["error"] = f"{type(exc).__name__}: {exc}"
            print(f"[drift] error: {state['error']}", flush=True)
        time.sleep(INTERVAL)


@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=loop, daemon=True, name="drift-loop").start()
    yield


app = FastAPI(title="Iris drift monitor", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok", "reference_model_version": state["reference_version"],
            "window_size_target": WINDOW_SIZE, "last_error": state["error"]}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/drift")
def drift():
    with lock:
        if state["result"] is None:
            return {"status": "waiting", "detail": f"at least {MIN_SAMPLES} predictions are needed",
                    "last_error": state["error"]}
        return {"status": "ok", "reference_model_version": state["reference_version"], **state["result"]}


def to_csv(header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return Response(buffer.getvalue(), media_type="text/csv")


@app.get("/reference.csv")
def reference_csv():
    """The reference used by the monitor (training data of the champion)."""
    with lock:
        reference = state["reference"]
    if reference is None:
        return Response("reference not loaded yet\n", status_code=503, media_type="text/plain")
    columns = [reference["features"][name] for name in FEATURES] + [reference["labels"]]
    return to_csv(FEATURES + ["prediction"], zip(*columns))


@app.get("/current.csv")
def current_csv():
    """The window of production inputs analysed by the monitor."""
    with lock:
        rows = state["rows"]
    return to_csv(FEATURES + ["prediction", "confidence"],
                  ([row[name] for name in FEATURES + ["prediction", "confidence"]] for row in rows))
