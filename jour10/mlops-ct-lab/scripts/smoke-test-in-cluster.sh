#!/usr/bin/env bash
# Run tests/smoke_test.py INSIDE the cluster with a Kubernetes Job and show its result.
set -euo pipefail
cd "$(dirname "$0")/.."

kubectl -n iris create configmap smoke-test-script --from-file=tests/smoke_test.py --dry-run=client -o yaml | kubectl apply -f -
kubectl -n iris delete job smoke-test --ignore-not-found
kubectl apply -f k8s/extras/smoke-test-job.yaml

result="timeout"
for _ in $(seq 60); do
  succeeded="$(kubectl -n iris get job smoke-test -o jsonpath='{.status.succeeded}')"
  failed="$(kubectl -n iris get job smoke-test -o jsonpath='{.status.failed}')"
  if [ "${succeeded:-0}" = "1" ]; then result="succeeded"; break; fi
  if [ "${failed:-0}" -ge 1 ]; then result="failed"; break; fi
  sleep 2
done

kubectl -n iris logs job/smoke-test || true
echo "Job smoke-test: $result"
[ "$result" = "succeeded" ]
