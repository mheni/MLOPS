"""Input validation (pure Python: easy to unit-test without Flask or a database)."""

FIELDS = ("sepal_length", "sepal_width", "petal_length", "petal_width")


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
