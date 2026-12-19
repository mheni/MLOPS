<#
.SYNOPSIS
  Build the 4 Docker images of the lab.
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

    Invoke-Step "iris-frontend:1.0" { docker build -t iris-frontend:1.0 app/frontend }
    Invoke-Step "iris-backend:1.0" { docker build -t iris-backend:1.0 app/backend }
    Invoke-Step "iris-model:1.0 (RandomForest)" { docker build -t iris-model:1.0 app/model-service }
    Invoke-Step "iris-model:2.0 (LogisticRegression)" {
        docker build --build-arg MODEL_KIND=logreg --build-arg MODEL_VERSION=2.0 -t iris-model:2.0 app/model-service
    }

    docker images --filter "reference=iris-*"
    Write-Host "Images ready. With kind: kind load docker-image <image>. With minikube: minikube image load <image>." -ForegroundColor Green
}
finally { Pop-Location }
