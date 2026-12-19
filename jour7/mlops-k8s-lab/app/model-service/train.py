"""Train a classifier on the Iris dataset and save it as model/model.pkl.

Usage:
    python train.py                              # RandomForest, version 1.0
    python train.py --model logreg --version 2.0 # LogisticRegression, version 2.0

In Atelier 06 this script is run INSIDE the Docker build (multi-stage Dockerfile),
so the model is always trained with the exact library versions of the image.
"""
import argparse
import json
import platform
from pathlib import Path

import joblib
import sklearn
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split

MODEL_DIR = Path("model")
MODELS = {
    "rf": lambda: RandomForestClassifier(n_estimators=100, random_state=42),
    "logreg": lambda: LogisticRegression(max_iter=1000, random_state=42),
}


def main():
    parser = argparse.ArgumentParser(description="Train the Iris classifier")
    parser.add_argument("--model", choices=sorted(MODELS), default="rf")
    parser.add_argument("--version", default="1.0")
    args = parser.parse_args()

    iris = load_iris()
    X_train, X_test, y_train, y_test = train_test_split(
        iris.data, iris.target, test_size=0.2, random_state=42, stratify=iris.target
    )

    model = MODELS[args.model]()
    model.fit(X_train, y_train)

    accuracy = accuracy_score(y_test, model.predict(X_test))
    print(f"Model: {type(model).__name__} | version {args.version}")
    print(f"Train size: {len(X_train)} | Test size: {len(X_test)}")
    print(f"Test accuracy: {accuracy:.3f}")

    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_DIR / "model.pkl")

    metadata = {
        "model_type": type(model).__name__,
        "model_version": args.version,
        "dataset": "iris",
        "classes": [str(c) for c in iris.target_names],
        "features": ["sepal_length", "sepal_width", "petal_length", "petal_width"],
        "test_accuracy": round(float(accuracy), 4),
        "sklearn_version": sklearn.__version__,
        "python_version": platform.python_version(),
    }
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Saved: {MODEL_DIR / 'model.pkl'} and {MODEL_DIR / 'metadata.json'}")


if __name__ == "__main__":
    main()
