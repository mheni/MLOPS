#!/usr/bin/env bash
# Build the images of the lab (application + MLflow server).   Usage: ./scripts/build-images.sh
set -euo pipefail
cd "$(dirname "$0")/.."            # run from the mlops-k8s-lab folder

# With minikube, the cluster has its OWN Docker engine: build the images inside it
# (same effect as running: eval $(minikube docker-env) before the script)
if [ "$(kubectl config current-context 2>/dev/null)" = "minikube" ] && [ -z "${MINIKUBE_ACTIVE_DOCKERD:-}" ]; then
  echo "==> minikube detected: building inside the minikube Docker engine"
  eval "$(minikube docker-env)"
fi

echo "==> iris-frontend:local";       docker build -t iris-frontend:local app/frontend
echo "==> iris-backend:local";        docker build -t iris-backend:local app/backend
echo "==> iris-model-service:local";  docker build -t iris-model-service:local app/model-service
echo "==> iris-drift-monitor:local";  docker build -t iris-drift-monitor:local app/drift-monitor
echo "==> iris-retrain-trigger:local"; docker build -t iris-retrain-trigger:local app/retrain-trigger
echo "==> mlops-mlflow:3.18.2 (MLflow server)"
docker build -t mlops-mlflow:3.18.2 mlflow

docker images --filter "reference=iris-*"
docker images --filter "reference=mlops-mlflow"
echo "Images ready. With kind instead of minikube: kind load docker-image <image>."
