# Development log

## 2026-11-18
- Created the project skeleton, the Python 3.12 virtual environment and the pinned dependencies.
- **Requirement change:** the project is now local only. There are no LLM or paid API calls. All seven agents were rewritten as deterministic Python services orchestrated by LangGraph. The UI never uses the words demo, simulated or mock. Email goes to a local outbox and interviews to the built-in calendar, and the app does not claim that any external service is connected.
- Built the models (17 tables), the Alembic initial migration, security (bcrypt + JWT + roles), document IO, the rule-based resume parser, the job analyser and the weighted matcher.
- Built the agent runtime (executions, events, tool-call logging, retries) and the LangGraph `StateGraph` with a phase router and conditional edges.
- Built the seed generator: 16 + 3 fictional resumes as real PDF and DOCX files. Seeding runs the actual workflow and then acts as the recruiter to fill every pipeline stage.
- Fixed bugs found by the seed smoke test:
  - Job Analysis Agent: a stale relationship cache caused a UNIQUE violation. It now queries `JobRequirement` directly.
  - The skill regex matched "JavaScript" inside "Node.js". Fixed by excluding a preceding `.` in the lookbehind.
- Built the FastAPI routers (60 endpoints plus a WebSocket) and the backend tests (24 pass).
- Built the React frontend: 13 pages, a component library and an assessment panel.
- Fixed frontend build problems:
  - Tailwind 4.0.0 crashed in its Vite plugin. Upgraded to 4.1.4.
  - PowerShell 5.1 wrote a UTF-8 BOM into `package.json`. The BOM was removed.
  - vitest and vite config types clashed. Split into `vitest.config.ts`.
- Wrote the PowerShell scripts. Fixes:
  - Vite binds to `localhost` (IPv6), so the start-script probe now uses `localhost`.
  - LangChain forces a pending-deprecation warning past normal filters. It is now suppressed at display time.
- Verified the live stack through the Vite proxy: login, dashboard, all agents with 0 failures, a live upload scored and queued for review, and WebSocket push with bad-token rejection.
- **Audit round 2.** A real two-column resume was parsed badly: the name came out as a sidebar phrase, the jobs were absorbed into Education, experience was 0 years and the phone number was missed. Fixes:
  - read PDFs in column order
  - name detection anchored to the email address
  - recover jobs without an Experience heading
  - education entries spread over several lines
  - wider degree coverage and skill-token cleanup
  - a regression test that reproduces the layout with a fictional person
- Added a full candidate delete (privacy) with SQLite secure_delete, login throttling, local-time timestamps and non-animated charts (they rendered empty in headless capture). Hardened setup.ps1 (Python 3.11–3.13; py probe under PS 5.1). 28 backend + 11 frontend tests pass.
- Produced three PDFs in `deliverables/` (setup guide, demo presentation guide, agents functionality) from HTML in `deliverables/build/`, printed with headless Edge using real screenshots of the running app.
