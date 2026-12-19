#!/usr/bin/env bash
# Show the state of MLflow, of the monitoring stack and of the application (pods, images, volumes, recent events).
echo "--- MLflow (namespace mlflow) ---"
kubectl -n mlflow get pods,svc,pvc
echo "--- Monitoring (namespace monitoring) ---"
kubectl -n monitoring get pods,svc
echo "--- Application (namespace iris) ---"
kubectl -n iris get deployments,statefulsets -o wide
kubectl -n iris get pods -o wide
kubectl -n iris get deployments -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{.spec.template.spec.containers[0].image}{"\n"}{end}'
kubectl -n iris get services,pvc
echo "--- Last 10 events ---"
kubectl -n iris get events --sort-by=.lastTimestamp | tail -n 10
