# HireFlow AI - one-time setup (Windows PowerShell 5.1+ / PowerShell 7)
# Creates the Python virtual environment, installs backend + frontend dependencies,
# creates .env and prepares the database with the sample workspace.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $Root 'backend'
$Frontend = Join-Path $Root 'frontend'

function Step($msg) { Write-Host ""; Write-Host "==> $msg" -ForegroundColor Cyan }
function Ok($msg) { Write-Host "    $msg" -ForegroundColor Green }

Step 'Checking prerequisites'
$pyExe = $null; $pyArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
  try {
    $prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    & py -3.12 --version 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $pyExe = 'py'; $pyArgs = @('-3.12') }
  } catch {} finally { $ErrorActionPreference = $prev }
}
if (-not $pyExe -and (Get-Command python -ErrorAction SilentlyContinue)) {
  $v = (& python --version) 2>&1
  if ("$v" -match 'Python 3\.1[1-3]\.') { $pyExe = 'python' }
  elseif ("$v" -match 'Python 3') { Write-Host "    Found $v - HireFlow AI needs Python 3.11, 3.12 or 3.13 (3.12 recommended)." -ForegroundColor Yellow }
}
if (-not $pyExe) { throw 'Python 3.12 is required (3.11-3.13 also work). Install it from https://www.python.org/downloads/ and re-run setup.ps1' }
Ok ("Python: " + ((& $pyExe @pyArgs --version) 2>&1))
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Node.js 20+ is required. Install it from https://nodejs.org/ and re-run setup.ps1' }
Ok ("Node.js: " + (node --version))

Step 'Creating Python virtual environment'
$venvPy = Join-Path $Backend '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) { & $pyExe @pyArgs -m venv (Join-Path $Backend '.venv') }
Ok $venvPy

Step 'Installing backend dependencies'
& $venvPy -m pip install --upgrade pip --quiet --disable-pip-version-check
& $venvPy -m pip install -r (Join-Path $Backend 'requirements.txt') --quiet --disable-pip-version-check
if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
Ok 'Backend dependencies installed'

Step 'Installing frontend dependencies'
Push-Location $Frontend
try {
  if (Test-Path 'node_modules') { cmd /c "npm install --no-audit --no-fund --loglevel=error" }
  else { cmd /c "npm ci --no-audit --no-fund --loglevel=error" }
  if ($LASTEXITCODE -ne 0) { throw 'npm install failed' }
} finally { Pop-Location }
Ok 'Frontend dependencies installed'

Step 'Configuring environment'
$envFile = Join-Path $Root '.env'
if (-not (Test-Path $envFile)) {
  $chars = (48..57) + (65..90) + (97..122)
  $secret = -join (1..48 | ForEach-Object { [char]($chars | Get-Random) })
  (Get-Content (Join-Path $Root '.env.example')) -replace '^SECRET_KEY=.*', "SECRET_KEY=$secret" | Set-Content $envFile -Encoding ascii
  Ok '.env created with a random SECRET_KEY'
} else { Ok '.env already exists (kept)' }

Step 'Preparing database (migrations + sample workspace)'
Push-Location $Backend
try {
  & $venvPy -W ignore -c "from app.seed.sample_data import ensure_seeded; ensure_seeded(); print('    Database ready')"
  if ($LASTEXITCODE -ne 0) { throw 'Database setup failed' }
} finally { Pop-Location }

Write-Host ""
Write-Host "Setup complete. Start HireFlow AI with:  .\start.ps1" -ForegroundColor Green
