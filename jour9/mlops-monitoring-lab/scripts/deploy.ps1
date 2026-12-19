<#
.SYNOPSIS
  Deploy (or update) the whole application in the "iris" namespace and wait until it is ready.
.EXAMPLE
  .\scripts\deploy.ps1
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    function Invoke-Step([string]$Title, [scriptblock]$Command) {
        Write-Host "==> $Title" -ForegroundColor Cyan
        & $Command
        if ($LASTEXITCODE -ne 0) { throw "Step failed: $Title (exit code $LASTEXITCODE)" }
    }

    $context = kubectl config current-context
    Write-Host "Kubernetes context: $context"
    if ($context -ne "docker-desktop") {
        Write-Warning "The context is not 'docker-desktop'. Check that this is the cluster you want."
    }

    if (-not (Test-Path "k8s/secret.env")) {
        Copy-Item "k8s/secret.env.example" "k8s/secret.env"
        Write-Warning "k8s/secret.env created from secret.env.example: change the password."
    }

    Invoke-Step "Namespace iris" { kubectl apply -f k8s/00-namespace.yaml }
    Invoke-Step "Manifests (kubectl apply -k k8s)" { kubectl apply -k k8s }

    foreach ($resource in "statefulset/db", "deployment/model-service", "deployment/backend", "deployment/frontend", "deployment/drift-monitor") {
        Invoke-Step "Waiting for $resource" { kubectl -n iris rollout status $resource --timeout=180s }
    }

    kubectl -n iris get pods -o wide
    Write-Host "Application ready: http://localhost:30080" -ForegroundColor Green
}
finally { Pop-Location }
