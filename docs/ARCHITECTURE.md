# Architecture

## Overview

```
 React SPA (Vite :5173) ──/api proxy──► FastAPI (:8000) ──► Services / Agents ──► SQLAlchemy ──► SQLite
        ▲   WebSocket /api/agents/ws          │                    ▲
        └──────── live agent events ──────────┘     LangGraph StateGraph (workflow/graph.py)
```

| Layer | Location | Responsibility |
|---|---|---|
| Frontend | `frontend/src` | UI only. Calls the REST API through Axios with a JWT bearer token. It holds no business logic and no secrets. |
| API | `backend/app/routers` | Validation (Pydantic), authentication and roles, organisation scoping, pagination, error shaping |
| Orchestration | `backend/app/workflow/graph.py` | The LangGraph `StateGraph`: phase router, agent nodes and conditional edges |
| Agents | `backend/app/agents` | One module per agent. Each is wrapped by `agent_node()`, which records executions, events, tool calls, timing and retries. |
| Deterministic services | `backend/app/services` | Resume parser, job analyser, matcher, skill taxonomy, document IO, pipeline actions, audit |
| Persistence | `backend/app/models.py`, `migrations/` | 17 tables, Alembic migrations |
| Seed | `backend/app/seed` | Generates fictional PDF and DOCX resumes and runs the real workflow over them |

## Separation of reasoning and business logic

- **Agents** reason about documents: they extract, analyse, score and recommend. Their output is structured data plus a short summary.
- **Business rules** live in `services/pipeline.py`: status transitions, approvals and conflict checks. Agents cannot skip these rules.
- **Human approval** is required to shortlist, to confirm an interview and to send an email. The API enforces this. For example, `request_interview` returns HTTP 400 unless the candidate has been shortlisted, and `dispatch_agent` raises an error if the communication has not been approved.

## LangGraph workflow

The graph has one `StateGraph` with a conditional router at `START`. Approval checkpoints end a run. When the recruiter decides, the API calls the graph again at the next phase. Durable state lives in the database (`applications.workflow_stage`, `approval_requests`), so a workflow survives a server restart and can resume at any phase.

```
START ─(phase)─► intake ─[valid?]─► intelligence ─[job?]─► job_analysis ─► matching ─► decision ─► communication(ack) ─► END
           ├────► job_analysis            (phase "match":    existing candidate → job)
           ├────► scheduling ─► END       (phase "schedule": after shortlist approval)
           ├────► communication ─► END    (phase "invite"/"message")
           └────► dispatch ─► END         (phase "dispatch": after email approval)
```

The conditional edges are `route_start`, `after_intake` (which stops on a rejected or duplicate file), `after_intelligence` (which stops when there is no job or extraction failed) and `ok_or_end` (which stops on any agent failure).

Shared state is `WorkflowState` (a TypedDict): ids, criteria, profile summary, `trail`, `errors`, `failed` and `halt`.

## Execution tracking

`agents/runtime.py::agent_node` wraps every node. It:
1. creates an `agent_executions` row (status `running`) and a `started` event
2. passes the agent an `AgentContext` with `ctx.tool(name, summary)`, which logs tool invocations, and `ctx.task()`
3. retries transient errors (`OperationalError`, `TransientAgentError`) up to 3 times and records a `retry` event for each attempt
4. records `success`, `skipped` or `failed`, plus duration, summary and the error, and emits a `completed` or `failed` event

The Agent Monitor reads these rows. Its WebSocket endpoint pushes new events every second. When the socket fails, the UI falls back to polling every 3 seconds.

## Security

- bcrypt password hashing; HS256 JWT with expiry; role ranks viewer < recruiter < admin
- Every query is scoped to the user's organisation
- Uploads: extension allow-list, size limit, magic-byte check, random stored names and path-traversal guard. Files are never executed or served statically.
- Document text is treated as data. The parser only matches patterns, so instructions inside a resume have no effect. A test confirms this.
- Matching uses only skills, experience and education. A test confirms that changing a candidate's name or location does not change the score.
- Audit log of logins, approvals, status changes and edits; CORS allow-list; security headers
- Secrets come from `.env`. No API keys are used or needed.
