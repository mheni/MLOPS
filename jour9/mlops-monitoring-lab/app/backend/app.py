"""Flask backend: glue between the web front-end, the model service and the database."""
import os
import socket
import time

import requests
from flask import Flask, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import create_engine, delete, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from metrics import CONFIDENCE, LATENCY, PREDICTIONS, REQUESTS
from models import Base, Prediction
from validation import validate_payload


def init_db(engine, retries: int = 15, delay: float = 2.0) -> None:
    """Create the tables, waiting for the database if it is not ready yet."""
    for attempt in range(1, retries + 1):
        try:
            Base.metadata.create_all(engine)
            return
        except SQLAlchemyError as exc:
            print(f"[init_db] attempt {attempt}/{retries} failed: {exc.__class__.__name__}", flush=True)
            time.sleep(delay)
    raise RuntimeError("Database is not reachable")


def create_app(database_url: str | None = None, model_service_url: str | None = None) -> Flask:
    app = Flask(__name__)
    database_url = database_url or os.environ["DATABASE_URL"]
    model_url = (model_service_url or os.getenv("MODEL_SERVICE_URL", "http://model-service:8000")).rstrip("/")

    engine = create_engine(database_url, pool_pre_ping=True)
    Session = sessionmaker(bind=engine)
    init_db(engine)

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def record_metrics(response):
        """Count every request and measure its duration (except the scrapes of /metrics)."""
        if request.path != "/metrics":
            endpoint = request.url_rule.rule if request.url_rule else "unmatched"
            REQUESTS.labels(request.method, endpoint, str(response.status_code)).inc()
            LATENCY.labels(endpoint).observe(time.perf_counter() - g.start)
        return response

    @app.get("/metrics")
    def metrics():
        """Read by Prometheus every 15 s."""
        return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    @app.get("/api/live")
    def live():
        """Liveness: the process answers. Used by the Kubernetes probes.
        `pod` shows which replica answered (load balancing demo)."""
        return jsonify(status="alive", pod=socket.gethostname())

    @app.get("/api/health")
    def health():
        """Readiness: the database AND the model service must answer."""
        status = {"database": "ok", "model_service": "ok"}
        try:
            with Session() as session:
                session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            status["database"] = "down"
        try:
            requests.get(f"{model_url}/health", timeout=2).raise_for_status()
        except requests.exceptions.RequestException:
            status["model_service"] = "down"
        healthy = all(v == "ok" for v in status.values())
        return jsonify(status="ok" if healthy else "degraded", **status), (200 if healthy else 503)

    @app.post("/api/predict")
    def predict():
        features, error = validate_payload(request.get_json(silent=True))
        if error:
            return jsonify(error=error), 400

        start = time.perf_counter()
        try:
            response = requests.post(f"{model_url}/predict", json=features, timeout=5)
            response.raise_for_status()
            result = response.json()
            label = result["prediction"]
            probabilities = result["probabilities"]
        except (requests.exceptions.RequestException, ValueError, KeyError):
            return jsonify(error="model service unavailable"), 503
        latency_ms = round((time.perf_counter() - start) * 1000, 1)

        confidence = max(probabilities.values())
        record = Prediction(
            **features,
            prediction=label,
            confidence=confidence,
            latency_ms=latency_ms,
        )
        try:
            with Session() as session:
                session.add(record)
                session.commit()
                body = record.to_dict()
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503

        PREDICTIONS.labels(label).inc()
        CONFIDENCE.observe(confidence)
        body.update(class_id=result.get("class_id"), probabilities=probabilities)
        return jsonify(body), 201

    @app.get("/api/history")
    def history():
        limit = min(max(request.args.get("limit", default=20, type=int), 1), 100)
        try:
            with Session() as session:
                rows = session.execute(
                    select(Prediction).order_by(Prediction.id.desc()).limit(limit)
                ).scalars().all()
                return jsonify([row.to_dict() for row in rows])
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503

    @app.get("/api/stats")
    def stats():
        try:
            with Session() as session:
                per_class = session.execute(
                    select(Prediction.prediction, func.count()).group_by(Prediction.prediction)
                ).all()
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503
        counts = {label: count for label, count in per_class}
        return jsonify(total=sum(counts.values()), per_class=counts)

    @app.delete("/api/history")
    def clear_history():
        try:
            with Session() as session:
                result = session.execute(delete(Prediction))
                session.commit()
                return jsonify(deleted=result.rowcount)
        except SQLAlchemyError:
            return jsonify(error="database unavailable"), 503

    return app
