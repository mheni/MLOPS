"""Unit tests of the input validation.  Run from the backend folder: python -m pytest -q"""
import pytest

from validation import validate_payload

VALID = {"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2}


def test_valid_payload():
    features, error = validate_payload(VALID)
    assert error is None
    assert features == VALID


def test_integers_are_accepted_and_converted():
    features, error = validate_payload({**VALID, "sepal_length": 5})
    assert error is None and features["sepal_length"] == 5.0


@pytest.mark.parametrize("payload", [None, [], "text", 42])
def test_payload_must_be_an_object(payload):
    assert validate_payload(payload)[1] == "a JSON object is expected"


def test_missing_field():
    payload = dict(VALID)
    del payload["petal_width"]
    assert validate_payload(payload)[1] == "missing field: petal_width"


@pytest.mark.parametrize("value", ["5.1", None, True, [1]])
def test_wrong_type(value):
    assert "must be a number" in validate_payload({**VALID, "sepal_width": value})[1]


@pytest.mark.parametrize("value", [0, -1, 20, 100, float("nan")])
def test_out_of_range(value):
    assert "between 0 and 20" in validate_payload({**VALID, "petal_length": value})[1]
