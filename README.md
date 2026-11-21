# HireFlow AI

**An autonomous recruitment platform where AI agents handle the repetitive work and people make the decisions.**

Seven specialised agents, orchestrated with **LangGraph**, take a candidate from uploaded resume to interview invitation.
Each consequential step (shortlisting, booking an interview, emailing a candidate) waits for a recruiter's approval.
All processing runs **locally and offline**. It needs no API keys and no paid services.

| | |
|---|---|
| Frontend | React 18 · Vite 6 · TypeScript · Tailwind CSS 4 · React Router · Axios · Recharts · Lucide |
| Backend | Python 3.12 · FastAPI · SQLAlchemy 2 · Pydantic 2 · Alembic · Uvicorn |
| Agents | LangGraph `StateGraph` with conditional routing, plus deterministic Python agents |
| Documents | PyMuPDF (PDF) · python-docx (DOCX) |
| Database | SQLite (works with PostgreSQL through `DATABASE_URL`) |

## Quick start (Windows PowerShell)

```powershell
cd D:\HireFlow-AI
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

The first run calls `setup.ps1` automatically. It creates the virtual environment, installs dependencies, writes `.env` and builds the sample workspace. Then open **http://localhost:5173**.

| Account | Email | Password | Role |
|---|---|---|---|
| Administrator | `admin@hireflow.ai` | `HireFlow@2026` | admin |
| Recruiter | `recruiter@hireflow.ai` | `Recruiter@2026` | recruiter |
| Hiring manager | `viewer@hireflow.ai` | `Viewer@2026` | viewer (read-only) |

Other scripts: `.\stop.ps1` stops both servers, `.\test.ps1` runs all automated tests, `.\setup.ps1` reinstalls.
API documentation is at **http://127.0.0.1:8000/docs**.

## The seven agents

| # | Agent | Responsibility |
|---|---|---|
| 1 | Resume Intake | Validates extension, size and file signature. Detects duplicates by SHA-256. Stores the file and forwards it. |
| 2 | Resume Intelligence | Extracts text with PyMuPDF or python-docx and parses contact details, skills, experience, education, projects, certifications and achievements. Missing data is left empty and never guessed. |
| 3 | Job Analysis | Turns a job description and the recruiter's inputs into structured required and preferred criteria. |
| 4 | Candidate Matching | Calculates an explainable weighted score from skills, experience and education, with evidence and stated uncertainty. |
| 5 | Decision Support | Groups candidates for recruiter review and opens a shortlist approval request. It **never rejects** a candidate. |
| 6 | Interview Scheduling | Proposes three conflict-free slots and waits for the recruiter to confirm one. |
| 7 | Communication | Drafts acknowledgements, invitations, follow-ups and reminders. It delivers a message only after approval. |

See [docs/AGENTS.md](docs/AGENTS.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Repository layout

```
backend/   FastAPI app, agents, LangGraph workflow, models, migrations, tests
frontend/  React app (11 modules), component library, vitest tests
docs/      Architecture, agents, database, API, installation, user guide, testing, deployment, log
sample_resumes/  Generated fictional resumes to upload live (created by setup)
setup.ps1 start.ps1 stop.ps1 test.ps1
```

Project status, test results and known limitations are in [PROJECT_STATUS.md](PROJECT_STATUS.md).
Printable guides (setup, demo presentation, agents) are in [deliverables/](deliverables/).
