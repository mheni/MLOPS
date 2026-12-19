#!/usr/bin/env bash
# Deploy (or update) the MLflow server in the "mlflow" namespace.   Usage: ./scripts/deploy-mlflow.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f k8s-mlflow/secret.env ]; then
  cp k8s-mlflow/secret.env.example k8s-mlflow/secret.env
  echo "WARNING: k8s-mlflow/secret.env created from secret.env.example: change the password."
fi

echo "==> Namespace mlflow";  kubectl apply -f k8s-mlflow/00-namespace.yaml
echo "==> Manifests";         kubectl apply -k k8s-mlflow
echo "==> Waiting for statefulset/mlflow-db"
kubectl -n mlflow rollout status statefulset/mlflow-db --timeout=180s
echo "==> Waiting for deployment/mlflow"
kubectl -n mlflow rollout status deployment/mlflow --timeout=300s

kubectl -n mlflow get pods,svc,pvc
if [ "$(kubectl config current-context)" = "minikube" ]; then
  url="http://$(minikube ip):30500"
else
  url="http://localhost:30500"
fi
echo "MLflow ready: $url"
echo "For the training scripts:  export MLFLOW_TRACKING_URI=$url"
