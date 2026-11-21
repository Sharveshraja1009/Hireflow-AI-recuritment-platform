# HireFlow AI - start backend (FastAPI :8000) and frontend (Vite :5173)
param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $Root 'backend'
$Frontend = Join-Path $Root 'frontend'
$Run = Join-Path $Root '.run'
New-Item -ItemType Directory -Force $Run | Out-Null

$venvPy = Join-Path $Backend '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy) -or -not (Test-Path (Join-Path $Frontend 'node_modules'))) {
  Write-Host 'First run detected - running setup.ps1' -ForegroundColor Yellow
  & (Join-Path $Root 'setup.ps1')
}

# stop anything left over from a previous run
& (Join-Path $Root 'stop.ps1') -Quiet

Write-Host 'Starting HireFlow AI backend  -> http://127.0.0.1:8000' -ForegroundColor Cyan
$be = Start-Process -FilePath $venvPy -ArgumentList '-W', 'ignore', '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000' `
  -WorkingDirectory $Backend -RedirectStandardOutput (Join-Path $Run 'backend.log') -RedirectStandardError (Join-Path $Run 'backend.err.log') `
  -WindowStyle Hidden -PassThru

Write-Host 'Starting HireFlow AI frontend -> http://localhost:5173' -ForegroundColor Cyan
$fe = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', 'npm run dev' -WorkingDirectory $Frontend `
  -RedirectStandardOutput (Join-Path $Run 'frontend.log') -RedirectStandardError (Join-Path $Run 'frontend.err.log') -WindowStyle Hidden -PassThru

@{ backend = $be.Id; frontend = $fe.Id } | ConvertTo-Json | Set-Content (Join-Path $Run 'pids.json') -Encoding ascii

Write-Host 'Waiting for the API (the first start builds the sample workspace, ~20s) ' -NoNewline
$ready = $false
for ($i = 0; $i -lt 150; $i++) {
  try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2; if ($r.status -eq 'ok') { $ready = $true; break } } catch {}
  if ($be.HasExited) { break }
  Write-Host '.' -NoNewline; Start-Sleep -Seconds 1
}
Write-Host ''
if (-not $ready) {
  Write-Host 'Backend failed to start. Last log lines:' -ForegroundColor Red
  Get-Content (Join-Path $Run 'backend.err.log') -Tail 25
  exit 1
}
for ($i = 0; $i -lt 60; $i++) {
  try { Invoke-WebRequest -Uri 'http://localhost:5173' -UseBasicParsing -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep -Seconds 1 }
}

Write-Host ''
Write-Host '  HireFlow AI is running' -ForegroundColor Green
Write-Host '  App:      http://localhost:5173'
Write-Host '  API docs: http://127.0.0.1:8000/docs'
Write-Host '  Login:    admin@hireflow.ai  /  HireFlow@2026'
Write-Host '  Logs:     .run\backend.err.log, .run\frontend.log'
Write-Host '  Stop:     .\stop.ps1'
if (-not $NoBrowser) { Start-Process 'http://localhost:5173' }
