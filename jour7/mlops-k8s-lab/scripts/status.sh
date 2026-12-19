#!/usr/bin/env bash
# Show the state of the application (objects, pods, volumes, recent events).
kubectl -n iris get deployments,statefulsets,hpa -o wide
kubectl -n iris get pods -o wide
kubectl -n iris get services,pvc
echo "--- Last 10 events ---"
kubectl -n iris get events --sort-by=.lastTimestamp | tail -n 10
