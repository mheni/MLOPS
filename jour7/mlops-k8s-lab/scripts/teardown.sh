#!/usr/bin/env bash
# Delete the application.
#   ./scripts/teardown.sh          the database volume (PVC) is KEPT    (~ docker compose down)
#   ./scripts/teardown.sh --purge  delete the namespace, data included  (~ docker compose down -v)
set -uo pipefail
cd "$(dirname "$0")/.."

if [ "${1:-}" = "--purge" ]; then
  echo "WARNING: deleting the namespace 'iris' and ALL its data (PVC included)..."
  kubectl delete namespace iris --ignore-not-found
else
  kubectl -n iris delete hpa model-service --ignore-not-found
  kubectl -n iris delete job smoke-test --ignore-not-found
  kubectl -n iris delete configmap smoke-test-script --ignore-not-found
  kubectl delete -k k8s --ignore-not-found
  echo "Application deleted. Volume kept:"
  kubectl -n iris get pvc
fi
