<#
.SYNOPSIS
  Deploy (or update) Prometheus, Grafana, Alertmanager and the retrain trigger ("monitoring" namespace).
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    if (-not (Test-Path "k8s-monitoring/grafana.env")) {
        Copy-Item "k8s-monitoring/grafana.env.example" "k8s-monitoring/grafana.env"
        Write-Warning "k8s-monitoring/grafana.env created from grafana.env.example: change the password."
    }
    if (-not (Test-Path "k8s-monitoring/github.env")) {
        Copy-Item "k8s-monitoring/github.env.example" "k8s-monitoring/github.env"
        Write-Warning "k8s-monitoring/github.env created from github.env.example: put your token and repository."
    }

    Invoke-Step "Namespace monitoring" { kubectl apply -f k8s-monitoring/00-namespace.yaml }
    Invoke-Step "Manifests (kubectl apply -k k8s-monitoring)" { kubectl apply -k k8s-monitoring }
    Invoke-Step "Waiting for deployment/prometheus" { kubectl -n monitoring rollout status deployment/prometheus --timeout=180s }
    Invoke-Step "Waiting for deployment/grafana" { kubectl -n monitoring rollout status deployment/grafana --timeout=180s }
    Invoke-Step "Waiting for deployment/alertmanager" { kubectl -n monitoring rollout status deployment/alertmanager --timeout=180s }
    Invoke-Step "Waiting for deployment/retrain-trigger" { kubectl -n monitoring rollout status deployment/retrain-trigger --timeout=180s }

    kubectl -n monitoring get pods,svc
    Write-Host "Prometheus: http://localhost:30900   Grafana: http://localhost:30300" -ForegroundColor Green
    Write-Host "Alertmanager: http://localhost:30903   Retrain trigger: http://localhost:30810/history" -ForegroundColor Green
}
finally { Pop-Location }
