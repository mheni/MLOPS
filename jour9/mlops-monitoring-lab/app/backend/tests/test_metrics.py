"""The backend exposes Prometheus metrics. The database is a temporary SQLite file and
the model service is replaced by a fake answer: no container needed.
Run from the backend folder:  python -m pytest -q
"""
import pytest

import app as backend_app

VALID = {"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2}


class FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"prediction": "setosa", "class_id": 0,
                "probabilities": {"setosa": 0.97, "versicolor": 0.02, "virginica": 0.01}}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(backend_app.requests, "post", lambda *args, **kwargs: FakeResponse())
    application = backend_app.create_app(f"sqlite:///{tmp_path / 'test.db'}", "http://model-service:8000")
    return application.test_client()


def metric_value(text, line_start):
    for line in text.splitlines():
        if line.startswith(line_start):
            return float(line.rsplit(" ", 1)[1])
    return 0.0


def test_metrics_endpoint_is_prometheus_text(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["Content-Type"]
    assert "iris_http_requests_total" in response.get_data(as_text=True)


def test_prediction_updates_counters(client):
    before = client.get("/metrics").get_data(as_text=True)
    assert client.post("/api/predict", json=VALID).status_code == 201
    after = client.get("/metrics").get_data(as_text=True)
    key = 'iris_predictions_total{prediction="setosa"}'
    assert metric_value(after, key) == metric_value(before, key) + 1
    req = 'iris_http_requests_total{endpoint="/api/predict",method="POST",status="201"}'
    assert metric_value(after, req) >= 1


def test_errors_and_route_templates(client):
    client.post("/api/predict", json={"sepal_length": -1})
    client.get("/api/history?limit=3")
    text = client.get("/metrics").get_data(as_text=True)
    assert 'endpoint="/api/predict",method="POST",status="400"' in text
    assert 'endpoint="/api/history"' in text          # the query string is NOT a label
    assert "limit=3" not in text
