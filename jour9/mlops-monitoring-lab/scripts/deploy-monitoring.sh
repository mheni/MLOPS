#!/usr/bin/env bash
# Deploy (or update) Prometheus and Grafana in the "monitoring" namespace.   Usage: ./scripts/deploy-monitoring.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f k8s-monitoring/grafana.env ]; then
  cp k8s-monitoring/grafana.env.example k8s-monitoring/grafana.env
  echo "WARNING: k8s-monitoring/grafana.env created from grafana.env.example: change the password."
fi

echo "==> Namespace monitoring";  kubectl apply -f k8s-monitoring/00-namespace.yaml
echo "==> Manifests";             kubectl apply -k k8s-monitoring
echo "==> Waiting for deployment/prometheus"
kubectl -n monitoring rollout status deployment/prometheus --timeout=180s
echo "==> Waiting for deployment/grafana"
kubectl -n monitoring rollout status deployment/grafana --timeout=180s

kubectl -n monitoring get pods,svc
if [ "$(kubectl config current-context)" = "minikube" ]; then
  ip="$(minikube ip)"
else
  ip="localhost"
fi
echo "Prometheus: http://$ip:30900   Grafana: http://$ip:30300"
