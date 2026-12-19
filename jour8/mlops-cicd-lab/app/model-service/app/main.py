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
from fastapi import FastAPI
from mlflow import MlflowClient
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


@app.post("/predict")
def predict(features: IrisFeatures):
    row = [[features.sepal_length, features.sepal_width,
            features.petal_length, features.petal_width]]
    label = str(model.predict(row)[0])
    proba = model.predict_proba(row)[0]
    return {
        "prediction": label,
        "class_id": CLASS_NAMES.index(label),
        "probabilities": {name: round(float(p), 3) for name, p in zip(CLASS_NAMES, proba)},
    }
