<#
.SYNOPSIS
  Show the state of the application (objects, pods, volumes, recent events).
#>
kubectl -n iris get deployments,statefulsets,hpa -o wide
kubectl -n iris get pods -o wide
kubectl -n iris get services,pvc
Write-Host "--- Last 10 events ---" -ForegroundColor Cyan
kubectl -n iris get events --sort-by=.lastTimestamp | Select-Object -Last 10
