<#
.SYNOPSIS
  Delete the application.
  Default : the database volume (PVC) is KEPT   (~ docker compose down)
  -Purge  : delete the namespace, data included (~ docker compose down -v)
.EXAMPLE
  .\scripts\teardown.ps1
  .\scripts\teardown.ps1 -Purge
#>
param([switch]$Purge)
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if ($Purge) {
        Write-Warning "Deleting the namespace 'iris' and ALL its data (PVC included)..."
        kubectl delete namespace iris --ignore-not-found
    }
    else {
        kubectl -n iris delete hpa model-service --ignore-not-found
        kubectl -n iris delete job smoke-test --ignore-not-found
        kubectl -n iris delete configmap smoke-test-script --ignore-not-found
        kubectl delete -k k8s --ignore-not-found
        Write-Host "Application deleted. Volume kept:" -ForegroundColor Green
        kubectl -n iris get pvc
    }
}
finally { Pop-Location }
