# MLflow tracking server + Model Registry (PostgreSQL backend, artifacts on a volume).
#   docker build -t mlops-mlflow:3.18.2 mlflow
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MLFLOW_DISABLE_TELEMETRY=true \
    MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false

COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt

RUN useradd --create-home --uid 10001 mlflow \
 && mkdir -p /mlartifacts \
 && chown 10001:10001 /mlartifacts
USER 10001
WORKDIR /home/mlflow

EXPOSE 5000

# The full command line (database URI, artifact storage...) is given by Kubernetes.
CMD ["mlflow", "server", "--host", "0.0.0.0", "--port", "5000"]
