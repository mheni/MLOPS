"""Iris classifier served as a REST API with FastAPI.

The model is NOT inside the image any more: at startup, the service asks the MLflow
Model Registry which version carries the alias MODEL_ALIAS (default "champion"),
then downloads and loads that version. Changing the alias + restarting the pods
deploys another model WITHOUT rebuilding the image.

Environment variables:
    MLFLOW_TRACKING_URI   e.g. http://mlflow.mlflow:5000
    MODEL_NAME            default "iris-classifier"
    MODEL_ALIAS           default "champion"
"""
import os
import socket
import time

import mlflow.sklearn
import sklearn
from fastapi import FastAPI, Response
from mlflow import MlflowClient
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

MODEL_NAME = os.getenv("MODEL_NAME", "iris-classifier")
MODEL_ALIAS = os.getenv("MODEL_ALIAS", "champion")


def load_from_registry(retries: int = 30, delay: float = 2.0):
    """Resolve the alias to a version number, then load THAT version (traceability)."""
    client = MlflowClient()
    for attempt in range(1, retries + 1):
        try:
            version = client.get_model_version_by_alias(MODEL_NAME, MODEL_ALIAS)
            model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}/{version.version}")
            run = client.get_run(version.run_id)
            print(f"[registry] loaded {MODEL_NAME} version {version.version} (alias {MODEL_ALIAS})", flush=True)
            return model, version, run
        except Exception as exc:  # registry not reachable yet, alias missing...
            print(f"[registry] attempt {attempt}/{retries} failed: {type(exc).__name__}: {exc}", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"Cannot load models:/{MODEL_NAME}@{MODEL_ALIAS} from the registry")


# Loaded ONCE at startup: if the registry or the alias is missing, the app refuses to start.
model, model_version, run = load_from_registry()
CLASS_NAMES = [str(c) for c in model.classes_]

# --- Prometheus metrics (GET /metrics) ---
MODEL_INFO = Gauge(
    "iris_model_info", "Model served by this pod (the value is always 1, the information is in the labels)",
    ["model_name", "model_alias", "model_version", "model_type"],
)
MODEL_INFO.labels(MODEL_NAME, MODEL_ALIAS, str(model_version.version), type(model).__name__).set(1)
MODEL_PREDICTIONS = Counter(
    "iris_model_predictions_total", "Predictions computed by the model", ["model_version", "prediction"],
)
INFERENCE = Histogram(
    "iris_model_inference_seconds", "Time spent in model.predict + predict_proba",
    buckets=(0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25),
)

app = FastAPI(title="Iris classifier", version="2.0.0")


class IrisFeatures(BaseModel):
    sepal_length: float = Field(gt=0, lt=20, description="Sepal length in cm", examples=[5.1])
    sepal_width: float = Field(gt=0, lt=20, description="Sepal width in cm", examples=[3.5])
    petal_length: float = Field(gt=0, lt=20, description="Petal length in cm", examples=[1.4])
    petal_width: float = Field(gt=0, lt=20, description="Petal width in cm", examples=[0.2])


@app.get("/")
def root():
    return {"message": "Iris classifier API. See /docs for the interactive documentation."}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_name": MODEL_NAME,
        "model_alias": MODEL_ALIAS,
        "model_version": model_version.version,
        "model": type(model).__name__,
        "run_id": model_version.run_id,
        "test_accuracy": run.data.metrics.get("test_accuracy"),
        "sklearn_version": sklearn.__version__,
        "pod": socket.gethostname(),
    }


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/predict")
def predict(features: IrisFeatures):
    row = [[features.sepal_length, features.sepal_width,
            features.petal_length, features.petal_width]]
    with INFERENCE.time():
        label = str(model.predict(row)[0])
        proba = model.predict_proba(row)[0]
    MODEL_PREDICTIONS.labels(str(model_version.version), label).inc()
    return {
        "prediction": label,
        "class_id": CLASS_NAMES.index(label),
        "probabilities": {name: round(float(p), 3) for name, p in zip(CLASS_NAMES, proba)},
    }
