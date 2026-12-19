"""Drift statistics (pure functions, no I/O: easy to test).

For each feature, the window of recent production inputs is compared with the
reference data (the training set of the model in production):
  * Kolmogorov-Smirnov test: p-value < P_THRESHOLD  ->  the feature has drifted
    (same test and threshold as Evidently for small numerical datasets);
  * PSI (Population Stability Index), an easy-to-read magnitude:
        < 0.1 stable   |   0.1 - 0.25 moderate change   |   > 0.25 significant change.
The dataset has drifted when the share of drifted features >= SHARE_THRESHOLD.
The predicted classes are compared with the classes of the training set
(chi-square goodness-of-fit test): this is "prediction drift".
"""
import numpy as np
from scipy.stats import chisquare, ks_2samp

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
CLASSES = ["setosa", "versicolor", "virginica"]
EPSILON = 1e-4


def psi(reference, current, bins=10):
    """Population Stability Index with bins built on the reference quantiles."""
    reference, current = np.asarray(reference, float), np.asarray(current, float)
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    ref_share = np.histogram(reference, edges)[0] / len(reference)
    cur_share = np.histogram(current, edges)[0] / len(current)
    ref_share, cur_share = np.clip(ref_share, EPSILON, None), np.clip(cur_share, EPSILON, None)
    return float(np.sum((cur_share - ref_share) * np.log(cur_share / ref_share)))


def share_psi(reference_shares, current_shares):
    ref = np.clip(np.asarray(reference_shares, float), EPSILON, None)
    cur = np.clip(np.asarray(current_shares, float), EPSILON, None)
    return float(np.sum((cur - ref) * np.log(cur / ref)))


def feature_drift(reference, current, p_threshold=0.05):
    test = ks_2samp(reference, current)
    p_value = float(test.pvalue)
    return {
        "ks_statistic": float(test.statistic),
        "p_value": p_value,
        "psi": psi(reference, current),
        "drifted": p_value < p_threshold,
        "reference_mean": float(np.mean(reference)),
        "current_mean": float(np.mean(current)),
    }


def prediction_drift(reference_labels, current_labels, p_threshold=0.05):
    ref_counts = np.array([list(reference_labels).count(c) for c in CLASSES], float)
    cur_counts = np.array([list(current_labels).count(c) for c in CLASSES], float)
    ref_share, cur_share = ref_counts / ref_counts.sum(), cur_counts / cur_counts.sum()
    expected = np.clip(ref_share, EPSILON, None) * cur_counts.sum()
    expected *= cur_counts.sum() / expected.sum()            # same total as observed
    p_value = float(chisquare(cur_counts, expected).pvalue)
    return {
        "p_value": p_value,
        "psi": share_psi(ref_share, cur_share),
        "drifted": p_value < p_threshold,
        "current_share": dict(zip(CLASSES, map(float, cur_share))),
        "reference_share": dict(zip(CLASSES, map(float, ref_share))),
    }


def compute_drift(reference, current, p_threshold=0.05, share_threshold=0.5):
    """reference: {"features": {name: [...]}, "labels": [...]}
    current:   {"features": {name: [...]}, "predictions": [...], "confidences": [...]}"""
    features = {name: feature_drift(reference["features"][name], current["features"][name], p_threshold)
                for name in FEATURES}
    drifted = sum(result["drifted"] for result in features.values())
    share = drifted / len(FEATURES)
    return {
        "window_size": len(current["predictions"]),
        "features": features,
        "drifted_features": drifted,
        "drift_share": share,
        "dataset_drift": share >= share_threshold,
        "prediction": prediction_drift(reference["labels"], current["predictions"], p_threshold),
        "mean_confidence": float(np.mean(current["confidences"])),
    }
