# Database

SQLAlchemy 2 models are in `backend/app/models.py` and Alembic migrations are in `backend/migrations/`. The default is SQLite at `backend/data/hireflow.db`, with WAL mode and `PRAGMA foreign_keys=ON`. To use PostgreSQL, set `DATABASE_URL`; the models avoid SQLite-only features.

Migrations run automatically at startup (`run_migrations()`). To run them manually:

```powershell
cd backend; .\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\alembic revision --autogenerate -m "change"   # after editing models
```

## Tables (17)

| Table | Purpose | Key columns / constraints |
|---|---|---|
| organizations | Tenant | name, industry, timezone |
| users | Accounts | unique email, bcrypt `hashed_password`, role (admin/recruiter/viewer), notification_prefs JSON |
| jobs | Openings | org FK, status (open/archived), required/preferred skills JSON, min_experience_years |
| job_requirements | Job Analysis Agent output | unique job FK, criteria JSON, source_hash cache key |
| candidates | People | org FK, indexed name and email |
| resumes | Uploaded files | stored_filename (random, unique), sha256 (indexed), status, error, raw_text, workflow_id |
| candidate_profiles | Resume Intelligence output | unique candidate FK, skills/education/experience/projects/certifications/achievements JSON, missing_fields |
| applications | Candidate ↔ job | **unique (candidate_id, job_id)**, status (9 pipeline states), workflow_stage, recommendation |
| matching_assessments | Matching Agent output (history kept) | scores, matched/missing skills, evidence, uncertainties, weights |
| interviews | Scheduling | proposed_slots JSON, scheduled_start/end, status, interviewer |
| communications | Emails | type, subject, body, status, provider (`local_outbox`), sent_at |
| approval_requests | Human checkpoints | type (shortlist/interview/communication), target_id, status, decided_by, comment |
| agent_executions | One row per agent run | workflow_id, agent_name, status, tool_invocations JSON, attempts, duration_ms, error |
| agent_events | Fine-grained timeline | execution FK, event_type (started/tool_call/retry/completed/failed/routed) |
| notifications | In-app alerts | org/user FK, is_read |
| integration_accounts | Optional external providers | unique (org, provider). This table is unused unless a provider is added. |
| audit_logs | Security trail | user, action, entity, details JSON |

Every table has an integer primary key. Mutable tables have `created_at` and `updated_at`. Foreign keys use `ON DELETE CASCADE` or `SET NULL` as appropriate. Indexes cover all foreign keys, status columns, workflow ids and timestamps.

## Data protection
- Resume files are stored under random UUID names in `backend/data/uploads/`. They are only served through an authenticated endpoint that is scoped to the organisation.
- API serialisers list their fields explicitly, so password hashes are never returned.
- `backend/data/` is in `.gitignore`.
