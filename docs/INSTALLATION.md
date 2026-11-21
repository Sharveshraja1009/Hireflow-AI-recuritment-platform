# Installation (Windows)

## Requirements
- Windows 10 or 11 with PowerShell 5.1+ (built in)
- **Python 3.12**: https://www.python.org/downloads/ (tick "Add to PATH" or install the `py` launcher)
- **Node.js 20 or 22**: https://nodejs.org/
- About 600 MB of disk space for dependencies. Docker is not required. API keys are not required.

## Install and run
```powershell
cd D:\HireFlow-AI
powershell -ExecutionPolicy Bypass -File .\setup.ps1   # once
powershell -ExecutionPolicy Bypass -File .\start.ps1   # every time
```
`setup.ps1` does the following:
1. checks Python and Node
2. creates `backend\.venv`
3. installs `backend\requirements.txt`
4. installs the frontend packages (`npm ci`)
5. creates `.env` with a random `SECRET_KEY`
6. runs the migrations and builds the sample workspace: 4 jobs and 16 fictional candidates, which go through the real agent workflow

`start.ps1` starts Uvicorn on port 8000 and Vite on port 5173 in the background, waits for the health check and opens the browser. Logs are written to `.run\`. To stop the servers, run `.\stop.ps1`.

After installation, everything works offline.

## Manual start (if you prefer two terminals)
```powershell
cd backend;  .\.venv\Scripts\python -m uvicorn app.main:app --port 8000
cd frontend; npm run dev
```

## Configuration (`.env`)
See `.env.example`. The main settings are `SECRET_KEY`, `DATABASE_URL`, `MAX_UPLOAD_MB`, `CORS_ORIGINS`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` and `AUTO_SEED_SAMPLE_DATA`.

## Troubleshooting
| Symptom | Fix |
|---|---|
| "running scripts is disabled" | Use `powershell -ExecutionPolicy Bypass -File .\start.ps1`, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Port 8000 or 5173 is in use | Run `.\stop.ps1`, which also frees ports held by other processes |
| Backend failed to start | See `.run\backend.err.log` |
| You want a clean database | Settings → Platform → Reset to sample data, or `cd backend; .\.venv\Scripts\python -m app.seed.sample_data` |
