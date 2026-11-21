# HireFlow AI - run all automated tests (backend pytest, frontend type-check + vitest)
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPy = Join-Path $Root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) { Write-Host 'Run .\setup.ps1 first' -ForegroundColor Red; exit 1 }
$results = [ordered]@{}

Write-Host ""; Write-Host "==> Backend tests (pytest)" -ForegroundColor Cyan
Push-Location (Join-Path $Root 'backend')
& $venvPy -m pytest -v -p no:cacheprovider -W ignore
$results['Backend tests (pytest)'] = $LASTEXITCODE
Pop-Location

Push-Location (Join-Path $Root 'frontend')
Write-Host ""; Write-Host "==> Frontend type-check (tsc)" -ForegroundColor Cyan
cmd /c "npx tsc -b"
$results['Frontend type-check (tsc)'] = $LASTEXITCODE
Write-Host ""; Write-Host "==> Frontend tests (vitest)" -ForegroundColor Cyan
cmd /c "npx vitest run"
$results['Frontend tests (vitest)'] = $LASTEXITCODE
Pop-Location

Write-Host ""; Write-Host "==> Summary" -ForegroundColor Cyan
$failed = 0
foreach ($k in $results.Keys) {
  if ($results[$k] -eq 0) { Write-Host ("  PASS  " + $k) -ForegroundColor Green } else { Write-Host ("  FAIL  " + $k) -ForegroundColor Red; $failed++ }
}
exit $failed
