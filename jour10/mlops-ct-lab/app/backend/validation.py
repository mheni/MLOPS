"""Input validation (pure Python: easy to unit-test without Flask or a database)."""

FIELDS = ("sepal_length", "sepal_width", "petal_length", "petal_width")
CLASSES = ("setosa", "versicolor", "virginica")


def validate_payload(payload):
    """Return (features, None) if the payload is valid, otherwise (None, error_message)."""
    if not isinstance(payload, dict):
        return None, "a JSON object is expected"
    features = {}
    for name in FIELDS:
        if name not in payload:
            return None, f"missing field: {name}"
        value = payload[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, f"{name} must be a number"
        if not (0 < value < 20):
            return None, f"{name} must be between 0 and 20 (exclusive)"
        features[name] = float(value)
    return features, None


def validate_feedback(payload):
    """Return (prediction_id, true_label, None) if valid, otherwise (None, None, error_message)."""
    if not isinstance(payload, dict):
        return None, None, "a JSON object is expected"
    prediction_id, true_label = payload.get("id"), payload.get("true_label")
    if isinstance(prediction_id, bool) or not isinstance(prediction_id, int) or prediction_id < 1:
        return None, None, "id must be a positive integer"
    if true_label not in CLASSES:
        return None, None, f"true_label must be one of {list(CLASSES)}"
    return prediction_id, true_label, None
