"""Ground-truth feedback and export of labelled data (temporary SQLite, fake model service).
Run from the backend folder:  python -m pytest -q
"""
import pytest

import app as backend_app
from validation import validate_feedback

VALID = {"sepal_length": 6.0, "sepal_width": 2.9, "petal_length": 4.5, "petal_width": 1.5}


class FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"prediction": "versicolor", "class_id": 1,
                "probabilities": {"setosa": 0.01, "versicolor": 0.9, "virginica": 0.09}}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(backend_app.requests, "post", lambda *args, **kwargs: FakeResponse())
    application = backend_app.create_app(f"sqlite:///{tmp_path / 'test.db'}", "http://model-service:8000")
    return application.test_client()


@pytest.mark.parametrize("payload, message", [
    (None, "a JSON object is expected"),
    ({"id": 0, "true_label": "setosa"}, "id must be a positive integer"),
    ({"id": "3", "true_label": "setosa"}, "id must be a positive integer"),
    ({"id": True, "true_label": "setosa"}, "id must be a positive integer"),
    ({"id": 3, "true_label": "rose"}, "true_label must be one of"),
])
def test_feedback_validation(payload, message):
    assert message in validate_feedback(payload)[2]


def test_feedback_is_stored_and_exported(client):
    first = client.post("/api/predict", json=VALID).get_json()["id"]
    second = client.post("/api/predict", json=VALID).get_json()["id"]
    client.post("/api/predict", json=VALID)                     # not labelled
    ok = client.post("/api/feedback", json={"id": first, "true_label": "versicolor"})
    wrong = client.post("/api/feedback", json={"id": second, "true_label": "virginica"})
    assert ok.get_json()["correct"] is True and wrong.get_json()["correct"] is False

    csv_text = client.get("/api/labelled").get_data(as_text=True).splitlines()
    assert csv_text[0] == "id,sepal_length,sepal_width,petal_length,petal_width,prediction,label"
    assert len(csv_text) == 1 + 2                              # only the labelled rows
    assert csv_text[1].startswith(f"{second},") and csv_text[1].endswith(",versicolor,virginica")

    metrics = client.get("/metrics").get_data(as_text=True)
    assert 'iris_feedback_total{correct="true"}' in metrics
    assert 'iris_feedback_total{correct="false"}' in metrics


def test_feedback_unknown_prediction(client):
    response = client.post("/api/feedback", json={"id": 999, "true_label": "setosa"})
    assert response.status_code == 404
