<#
.SYNOPSIS
  Deploy (or update) the MLflow server in the "mlflow" namespace and wait until it is ready.
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    if (-not (Test-Path "k8s-mlflow/secret.env")) {
        Copy-Item "k8s-mlflow/secret.env.example" "k8s-mlflow/secret.env"
        Write-Warning "k8s-mlflow/secret.env created from secret.env.example: change the password."
    }

    Invoke-Step "Namespace mlflow" { kubectl apply -f k8s-mlflow/00-namespace.yaml }
    Invoke-Step "Manifests (kubectl apply -k k8s-mlflow)" { kubectl apply -k k8s-mlflow }
    Invoke-Step "Waiting for statefulset/mlflow-db" { kubectl -n mlflow rollout status statefulset/mlflow-db --timeout=180s }
    Invoke-Step "Waiting for deployment/mlflow" { kubectl -n mlflow rollout status deployment/mlflow --timeout=300s }

    kubectl -n mlflow get pods,svc,pvc
    Write-Host "MLflow ready: http://localhost:30500" -ForegroundColor Green
    Write-Host 'For the training scripts:  $env:MLFLOW_TRACKING_URI = "http://localhost:30500"'
}
finally { Pop-Location }
