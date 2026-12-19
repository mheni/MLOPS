#!/usr/bin/env bash
# Deploy (or update) the whole application and wait until it is ready.   Usage: ./scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

context="$(kubectl config current-context)"
echo "Kubernetes context: $context"
case "$context" in
  docker-desktop|minikube) ;;
  *) echo "WARNING: the context is neither 'docker-desktop' nor 'minikube'. Check that this is the cluster you want." ;;
esac

if [ ! -f k8s/secret.env ]; then
  cp k8s/secret.env.example k8s/secret.env
  echo "WARNING: k8s/secret.env created from secret.env.example: change the password."
fi

echo "==> Namespace iris";  kubectl apply -f k8s/00-namespace.yaml
echo "==> Manifests";       kubectl apply -k k8s
for resource in statefulset/db deployment/model-service deployment/backend deployment/frontend deployment/drift-monitor; do
  echo "==> Waiting for $resource"
  kubectl -n iris rollout status "$resource" --timeout=180s
done

kubectl -n iris get pods -o wide
if [ "$context" = "minikube" ]; then
  url="http://$(minikube ip):30080"
else
  url="http://localhost:30080"
fi
echo "Application ready: $url"
echo "For the tests:  export BASE_URL=$url"
