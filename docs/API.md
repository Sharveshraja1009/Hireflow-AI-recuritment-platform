# API

The base URL is `http://127.0.0.1:8000`. When you use the frontend, requests go through the Vite proxy at `/api`. Interactive Swagger documentation is at **`/docs`**.

Authentication works like this: `POST /api/auth/login` returns `access_token`. Send it as `Authorization: Bearer <token>` on every other request.

Roles: **viewer** can read. **recruiter** can also create, update and approve. **admin** can also manage users and organisation settings and reset the sample data.

List endpoints return `{items, total, page, page_size}` and accept `page` and `page_size`. Errors return `{detail}`; validation errors also include `errors[]`.

| Area | Method & path | Notes |
|---|---|---|
| Auth | `POST /api/auth/login` · `POST /api/auth/logout` · `GET /api/auth/me` | |
| Users | `GET/POST /api/users` · `PATCH /api/users/{id}` (admin) · `PATCH /api/users/me` | profile, preferences, password change |
| Jobs | `GET/POST /api/jobs` · `GET/PUT /api/jobs/{id}` · `POST /api/jobs/{id}/archive · /reopen · /analyze` | filters: `status`, `q`. Create and update run the Job Analysis Agent. |
| Candidates | `GET /api/candidates` · `GET/PATCH/DELETE /api/candidates/{id}` · `POST /api/candidates/{id}/apply` | filters: `q`, `skill`, `job_id`, `status`, `min_experience`. `apply` runs the match phase. |
| Resumes | `POST /api/resumes/upload` (multipart `files[]`, optional `job_id`) · `GET /api/resumes` · `GET /api/resumes/status?ids=` · `GET /api/resumes/{id}` · `GET /api/resumes/{id}/file` · `POST /api/resumes/{id}/reprocess` | upload returns `queued`, `duplicate` or `rejected` for each file. The workflow runs in the background. |
| Applications | `GET /api/applications` · `GET /api/applications/{id}` · `PATCH /api/applications/{id}/status` · `POST /api/applications/{id}/rematch` · `POST /api/applications/{id}/interviews` | `interviews` runs the Scheduling Agent and needs a shortlisted candidate |
| Pipeline | `GET /api/pipeline?job_id=` | 9 columns |
| Matching | `GET /api/matching/job/{job_id}` · `GET /api/matching/compare?application_ids=1,2` · `GET /api/matching/assessments/{id}` | ranked results; compare 2–5 |
| Approvals | `GET /api/approvals?status=&approval_type=` · `POST /api/approvals/{id}/decision` `{approve, comment, subject?, body?}` | shortlist and communication decisions. Approving an email dispatches it. |
| Interviews | `GET /api/interviews` · `POST /api/interviews/{id}/confirm` `{slot_index}` · `/reschedule` · `/cancel` · `/complete` `{feedback}` | confirming runs the Communication Agent to draft the invitation |
| Communications | `GET /api/communications` · `GET /api/communications/templates` · `POST /api/communications/generate` `{application_id, comm_type}` · `PATCH /api/communications/{id}` · `GET /api/communications/{id}/eml` | |
| Agents | `GET /api/agents` · `GET /api/agents/graph` · `GET /api/agents/executions` · `GET /api/agents/workflows/{id}` · `GET /api/agents/events?after_id=` · `WS /api/agents/ws?token=` | |
| Insights | `GET /api/dashboard` · `GET /api/analytics?weeks=` · `GET /api/notifications` · `POST /api/notifications/read-all` | |
| Settings | `GET /api/settings` · `PATCH /api/settings/organization` · `GET /api/settings/audit-logs` · `POST /api/settings/reset-sample-data` | the last three require admin |
| System | `GET /api/health` | |

In total there are 60 REST endpoints and 1 WebSocket.
