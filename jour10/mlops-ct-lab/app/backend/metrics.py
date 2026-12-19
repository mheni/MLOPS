"""Prometheus metrics of the backend (exposed on GET /metrics, NOT published by nginx).

Labels use the route TEMPLATE (/api/history), never the raw URL (/api/history?limit=7):
a label must have a small, bounded set of values, otherwise Prometheus explodes.
"""
from prometheus_client import Counter, Histogram

REQUESTS = Counter(
    "iris_http_requests_total", "HTTP requests handled by the backend",
    ["method", "endpoint", "status"],
)
LATENCY = Histogram(
    "iris_http_request_duration_seconds", "Duration of the backend HTTP requests",
    ["endpoint"], buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
PREDICTIONS = Counter(
    "iris_predictions_total", "Predictions returned to the users", ["prediction"],
)
FEEDBACK = Counter(
    "iris_feedback_total", "Ground-truth labels received, compared with the prediction", ["correct"],
)
CONFIDENCE = Histogram(
    "iris_prediction_confidence", "Confidence (highest probability) of each prediction",
    buckets=(0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0),
)
