#!/usr/bin/env bash
# Build the 4 Docker images of the lab.   Usage: ./scripts/build-images.sh
set -euo pipefail
cd "$(dirname "$0")/.."            # run from the mlops-k8s-lab folder

# With minikube, the cluster has its OWN Docker engine: build the images inside it
# (same effect as running: eval $(minikube docker-env) before the script)
if [ "$(kubectl config current-context 2>/dev/null)" = "minikube" ] && [ -z "${MINIKUBE_ACTIVE_DOCKERD:-}" ]; then
  echo "==> minikube detected: building inside the minikube Docker engine"
  eval "$(minikube docker-env)"
fi

echo "==> iris-frontend:1.0";  docker build -t iris-frontend:1.0 app/frontend
echo "==> iris-backend:1.0";   docker build -t iris-backend:1.0 app/backend
echo "==> iris-model:1.0 (RandomForest)"
docker build -t iris-model:1.0 app/model-service
echo "==> iris-model:2.0 (LogisticRegression)"
docker build --build-arg MODEL_KIND=logreg --build-arg MODEL_VERSION=2.0 -t iris-model:2.0 app/model-service

docker images --filter "reference=iris-*"
echo "Images ready. With kind instead of minikube: kind load docker-image <image>."
