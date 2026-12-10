"""Train a small classifier on the Iris dataset and save it as model/model.pkl."""
import json
import platform
from pathlib import Path

import joblib
import sklearn
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split

MODEL_DIR = Path("model")


def main():
    iris = load_iris()
    X_train, X_test, y_train, y_test = train_test_split(
        iris.data, iris.target, test_size=0.2, random_state=42, stratify=iris.target
    )

    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)

    accuracy = accuracy_score(y_test, model.predict(X_test))
    print(f"Train size: {len(X_train)} | Test size: {len(X_test)}")
    print(f"Test accuracy: {accuracy:.3f}")

    MODEL_DIR.mkdir(exist_ok=True)
    joblib.dump(model, MODEL_DIR / "model.pkl")

    metadata = {
        "model_type": "RandomForestClassifier",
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
