"""Iris classifier served as a REST API with FastAPI."""
import json
import os
import socket
from pathlib import Path

import joblib
from fastapi import FastAPI
from pydantic import BaseModel, Field

MODEL_PATH = Path(os.getenv("MODEL_PATH", "model/model.pkl"))
METADATA_PATH = MODEL_PATH.with_name("metadata.json")

# Loaded ONCE at startup: if the file is missing or incompatible, the app refuses to start.
model = joblib.load(MODEL_PATH)
metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
CLASS_NAMES = metadata["classes"]

app = FastAPI(title="Iris classifier", version="1.0.0")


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
    return {"status": "ok", "model": metadata["model_type"],
            "model_version": metadata.get("model_version", "1.0"),
            "test_accuracy": metadata["test_accuracy"],
            "sklearn_version": metadata["sklearn_version"],
            "pod": socket.gethostname()}


@app.post("/predict")
def predict(features: IrisFeatures):
    row = [[features.sepal_length, features.sepal_width,
            features.petal_length, features.petal_width]]
    class_id = int(model.predict(row)[0])
    proba = model.predict_proba(row)[0]
    return {
        "prediction": CLASS_NAMES[class_id],
        "class_id": class_id,
        "probabilities": {name: round(float(p), 3) for name, p in zip(CLASS_NAMES, proba)},
    }
