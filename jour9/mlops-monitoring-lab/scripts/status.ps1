<#
.SYNOPSIS
  Show the state of MLflow, of the monitoring stack and of the application (pods, images, volumes, recent events).
#>
Write-Host "--- MLflow (namespace mlflow) ---" -ForegroundColor Cyan
kubectl -n mlflow get pods,svc,pvc
Write-Host "--- Monitoring (namespace monitoring) ---" -ForegroundColor Cyan
kubectl -n monitoring get pods,svc
Write-Host "--- Application (namespace iris) ---" -ForegroundColor Cyan
kubectl -n iris get deployments,statefulsets -o wide
kubectl -n iris get pods -o wide
kubectl -n iris get deployments -o jsonpath="{range .items[*]}{.metadata.name}{'  '}{.spec.template.spec.containers[0].image}{'\n'}{end}"
kubectl -n iris get services,pvc
Write-Host "--- Last 10 events ---" -ForegroundColor Cyan
kubectl -n iris get events --sort-by=.lastTimestamp | Select-Object -Last 10
