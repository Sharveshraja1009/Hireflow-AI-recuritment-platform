# HireFlow AI - stop the backend and frontend started by start.ps1
param([switch]$Quiet)
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $Root '.run\pids.json'
$stopped = 0
if (Test-Path $pidFile) {
  $p = Get-Content $pidFile -Raw | ConvertFrom-Json
  foreach ($id in @($p.backend, $p.frontend)) {
    if ($id -and (Get-Process -Id $id -ErrorAction SilentlyContinue)) { taskkill /PID $id /T /F 2>&1 | Out-Null; $stopped++ }
  }
  Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}
# free the ports if something is still listening (e.g. a server started manually)
foreach ($port in 8000, 5173) {
  try {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction Stop | Select-Object -ExpandProperty OwningProcess -Unique |
      ForEach-Object { if ($_ -gt 4) { taskkill /PID $_ /T /F 2>&1 | Out-Null; $stopped++ } }
  } catch {}
}
if (-not $Quiet) {
  if ($stopped) { Write-Host 'HireFlow AI stopped.' -ForegroundColor Green } else { Write-Host 'HireFlow AI was not running.' }
}
