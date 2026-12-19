<#
.SYNOPSIS
  Run tests/smoke_test.py INSIDE the cluster with a Kubernetes Job and show its result.
#>
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    # 1. The test script goes into a ConfigMap (re-created at each run)
    kubectl -n iris create configmap smoke-test-script --from-file=tests/smoke_test.py --dry-run=client -o yaml | kubectl apply -f -
    if ($LASTEXITCODE -ne 0) { throw "ConfigMap creation failed" }

    # 2. A Job cannot be modified: delete the previous one, then create it again
    kubectl -n iris delete job smoke-test --ignore-not-found
    kubectl apply -f k8s/extras/smoke-test-job.yaml
    if ($LASTEXITCODE -ne 0) { throw "Job creation failed" }

    # 3. Wait for the end of the Job (success or failure), at most 2 minutes
    $result = "timeout"
    for ($i = 0; $i -lt 60; $i++) {
        $succeeded = kubectl -n iris get job smoke-test -o jsonpath="{.status.succeeded}"
        $failed = kubectl -n iris get job smoke-test -o jsonpath="{.status.failed}"
        if ($succeeded -eq "1") { $result = "succeeded"; break }
        if ($failed -ge 1) { $result = "failed"; break }
        Start-Sleep -Seconds 2
    }

    kubectl -n iris logs job/smoke-test
    if ($result -eq "succeeded") { Write-Host "Job smoke-test: SUCCEEDED" -ForegroundColor Green }
    else { Write-Host "Job smoke-test: $result" -ForegroundColor Red; exit 1 }
}
finally { Pop-Location }
