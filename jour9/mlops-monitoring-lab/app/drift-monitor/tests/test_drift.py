"""Unit tests of the drift statistics.  Run from app/drift-monitor:  python -m pytest -q"""
import numpy as np
import pytest

from app.drift import CLASSES, FEATURES, compute_drift, psi

rng = np.random.default_rng(0)


def dataset(n, shift=0.0, classes=(1 / 3, 1 / 3, 1 / 3)):
    means = {"sepal_length": 5.8, "sepal_width": 3.0, "petal_length": 3.8, "petal_width": 1.2}
    features = {name: (rng.normal(mean, 0.4, n) + (shift if name.startswith("petal") else 0)).round(1).tolist()
                for name, mean in means.items()}
    labels = rng.choice(CLASSES, size=n, p=classes).tolist()
    return features, labels


def make(n=100, shift=0.0, classes=(1 / 3, 1 / 3, 1 / 3)):
    features, labels = dataset(n, shift, classes)
    return {"features": features, "predictions": labels, "confidences": [0.9] * n}


REFERENCE_FEATURES, REFERENCE_LABELS = dataset(120)
REFERENCE = {"features": REFERENCE_FEATURES, "labels": REFERENCE_LABELS}


def test_psi_is_zero_for_identical_data():
    values = rng.normal(0, 1, 500)
    assert psi(values, values) == pytest.approx(0.0, abs=1e-9)


def test_psi_grows_with_the_shift():
    values = rng.normal(0, 1, 500)
    assert psi(values, values + 0.5) < psi(values, values + 2.0)


def test_same_distribution_is_not_drift():
    result = compute_drift(REFERENCE, make())
    assert result["dataset_drift"] is False
    assert set(result["features"]) == set(FEATURES)


def test_shifted_petals_are_detected():
    result = compute_drift(REFERENCE, make(shift=1.5))
    assert result["features"]["petal_length"]["drifted"]
    assert result["features"]["petal_width"]["drifted"]
    assert not result["features"]["sepal_width"]["drifted"]
    assert result["drift_share"] == 0.5 and result["dataset_drift"] is True


def test_prediction_drift_on_class_proportions():
    result = compute_drift(REFERENCE, make(classes=(0.05, 0.15, 0.80)))
    assert result["prediction"]["drifted"]
    assert result["prediction"]["current_share"]["virginica"] > 0.6


def test_mean_confidence_and_window_size():
    result = compute_drift(REFERENCE, make(n=40))
    assert result["window_size"] == 40
    assert result["mean_confidence"] == pytest.approx(0.9)
