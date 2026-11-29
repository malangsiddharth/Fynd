# Windows-native equivalent of run_regression_demo.sh
# ASCII-only: do not introduce em dashes, smart quotes, or other non-ASCII.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
New-Item -ItemType Directory -Force -Path evidence | Out-Null
$backup = ".store_backup.py"

Write-Host "=== [1/3] Baseline (correct implementation) ==="
pytest -q --no-header 2>&1 | Tee-Object -FilePath evidence/passing_run.txt
if ($LASTEXITCODE -ne 0) { throw "Baseline run failed - fix before continuing." }

Write-Host ""
Write-Host "=== [2/3] Introducing regression (deduct during validation) ==="
Copy-Item app/store.py $backup
Copy-Item regression/store_buggy.py app/store.py

$regressionPassed = $false
try {
    pytest -q --no-header 2>&1 | Tee-Object -FilePath evidence/regression_run.txt
    if ($LASTEXITCODE -eq 0) { $regressionPassed = $true }
} catch {
    # pytest exits non-zero on failure - expected here, swallow and continue
}
Copy-Item $backup app/store.py
Remove-Item $backup

Write-Host ""
Write-Host "=== [3/3] Restored (rerun must pass) ==="
pytest -q --no-header 2>&1 | Tee-Object -FilePath evidence/restored_run.txt
if ($LASTEXITCODE -ne 0) { throw "Restored run failed - the correct file was not restored." }

if ($regressionPassed) {
    Write-Error "Regression run did NOT fail - the suite has a coverage gap!"
    exit 1
}
Write-Host ""
Write-Host "OK - regression caught, restored. Evidence in evidence\*.txt"