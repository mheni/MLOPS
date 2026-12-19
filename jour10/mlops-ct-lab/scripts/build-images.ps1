<#
.SYNOPSIS
  Build the images of the lab (application + MLflow server) for the local cluster.
.EXAMPLE
  .\scripts\build-images.ps1
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)   # run from the mlops-k8s-lab folder
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    Invoke-Step "iris-frontend:local" { docker build -t iris-frontend:local app/frontend }
    Invoke-Step "iris-backend:local" { docker build -t iris-backend:local app/backend }
    Invoke-Step "iris-model-service:local" { docker build -t iris-model-service:local app/model-service }
    Invoke-Step "iris-drift-monitor:local" { docker build -t iris-drift-monitor:local app/drift-monitor }
    Invoke-Step "iris-retrain-trigger:local" { docker build -t iris-retrain-trigger:local app/retrain-trigger }
    Invoke-Step "mlops-mlflow:3.18.2 (MLflow server)" { docker build -t mlops-mlflow:3.18.2 mlflow }

    docker images --filter "reference=iris-*"
    docker images --filter "reference=mlops-mlflow"
    Write-Host "Images ready. With kind: kind load docker-image <image>. With minikube: minikube image load <image>." -ForegroundColor Green
}
finally { Pop-Location }
