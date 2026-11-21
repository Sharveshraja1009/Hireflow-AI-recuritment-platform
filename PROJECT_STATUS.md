# Project status — HireFlow AI

_Last updated: 2026-11-18 (audit round 2)_

## Current task
None. All acceptance criteria are met. The project is ready for demonstration.

## Completed
- [x] Application starts with `start.ps1`, which runs setup automatically on first use. `stop.ps1`, `setup.ps1` and `test.ps1` also work.
- [x] Frontend and backend communicate through the Vite proxy (REST and WebSocket).
- [x] SQLite database with 17 tables, foreign keys, indexes and an Alembic migration that runs at startup.
- [x] Authentication: bcrypt, JWT, protected routes, roles (admin, recruiter, viewer), user management.
- [x] Job management: create, edit, archive and reopen jobs; view details and applicants; automatic criteria analysis.
- [x] Resume upload: drag and drop, several files at once, progress, validation, duplicate detection, status polling, retry.
- [x] PDF extraction (PyMuPDF) and DOCX extraction (python-docx, including tables); corrupt files fail cleanly.
- [x] Candidate profiles are stored and shown: skills, experience, education, projects, certifications, achievements, resume preview, history.
- [x] Job Analysis Agent produces structured criteria.
- [x] Candidate matching: an explainable weighted score with evidence, missing skills and stated uncertainty. Up to 4 candidates can be compared.
- [x] LangGraph `StateGraph` coordinates all 7 agents through a phase router and conditional edges.
- [x] Agent executions and events are recorded. The Agent Monitor shows a live WebSocket feed and falls back to polling.
- [x] Recruiter approval for shortlists, interview confirmation and every outgoing email. No candidate is ever rejected automatically.
- [x] Recruitment pipeline: 9 stages on a drag-and-drop board.
- [x] Interview proposals with conflict checking, confirmation, rescheduling, cancellation, completion with feedback, and a calendar.
- [x] Email generation for 4 templates, with editing before approval; approved emails are delivered as `.eml` files to the local outbox.
- [x] Dashboard and analytics are calculated from live database data.
- [x] Sample workspace: 4 open jobs and 1 archived; 16 fictional candidates with PDF and DOCX resumes; 3 more resumes for live upload. Every pipeline stage is filled. It can be reset from Settings or the CLI.
- [x] Automated tests run and pass (see below).
- [x] Documentation: README and 9 documents in `docs/`.

## Incomplete / out of scope
- Gmail and Google Calendar are not connected. The current version is local only by design. DEPLOYMENT.md shows where a provider would plug in.
- The pipeline board supports drag and drop with a mouse. On touch devices, use the status dropdown on the candidate page.

## Audit round 2 — fixes
- Resume reader: two-column PDFs are now read in column order. The name is taken from next to the email, not from sidebar phrases. Jobs listed without an "Experience" heading or with single years are recovered, with experience flagged as estimated. Stacked education entries and BA/MA/BBA/MCom degrees are recognised. Skill fragments and section labels are filtered out.
- Privacy: an admin-only **Delete candidate** button removes the resume file, profile, applications, emails (including .eml files), agent logs that mention the candidate, notifications, and personal details in the audit log. SQLite `secure_delete` now overwrites deleted data on disk.
- Security: failed logins are limited to 8 per email/IP every 10 minutes, after which the server returns HTTP 429.
- UI: timestamps now show in local time (they were shown as UTC). Chart animations are turned off so charts render reliably on any machine and in exports.
- Setup: the Python version check now accepts only 3.11–3.13, and the `py` launcher probe no longer aborts on Windows PowerShell 5.1.
- Tests: 4 new tests, for the two-column layout, single-column order, candidate deletion and login throttling.

## Known limitations
- The resume parser is rule-based. It handles standard and two-column layouts, but image-only scans need OCR, which is not included. Unusual formats can produce partial profiles. Missing fields are flagged in the UI and never guessed.
- Skill matching uses a taxonomy of about 60 skills with aliases. A skill outside it is kept only if it is listed explicitly in the Skills section.
- Agent-execution queries are not filtered by organisation. This is fine for the single-organisation installation, but a multi-tenant deployment would need that filter.
- Times are stored as naive UTC; interview slots are wall-clock times between 10:00 and 18:00.

## External credentials needed
None.

## Test results (executed 2026-11-18 with `.\test.ps1`, exit code 0)
| Suite | Result |
|---|---|
| Backend pytest | **28 passed** |
| Frontend `tsc -b` | **passed** (0 errors) |
| Frontend vitest | **11 passed** |
| Production build `vite build` | **passed** |
| Live smoke test (start.ps1, through the proxy) | login, dashboard and all 7 agents worked with 0 failures; a live PDF upload was scored 96.2 and moved to Awaiting Review; WebSocket push worked and a bad token was rejected |

## Next steps (optional enhancements)
1. Add OAuth providers for Gmail and Google Calendar behind the existing approval gates.
2. Expand the skill taxonomy, or let admins edit it.
3. Add OCR (for example Tesseract) for scanned resumes.
4. Filter agent-execution queries by organisation for multi-tenant use.

## Recovery instructions
To resume from the repository state: run `git log` to see where things stand, then `.\setup.ps1` (it is safe to repeat), `.\test.ps1` and `.\start.ps1`.
