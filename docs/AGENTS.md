# Agents

All seven agents are local Python services. They do not call any external AI service. Every agent is a LangGraph node wrapped by `agent_node()` (see ARCHITECTURE.md). The engine is recorded as `hireflow-local`.

## 1. Resume Intake Agent — `agents/intake.py`
- **Input:** `resume_id`
- **Tools:** `file_store.read`, `validator.check` (extension, size limit, PDF `%PDF` or DOCX `PK` signature), `dedupe.sha256_lookup`
- **Output:** the resume status becomes `validated`, `duplicate` or `failed`. The state `halt` flag stops the graph for duplicate or rejected files.
- The upload endpoint also rejects invalid or duplicate files immediately, so the user gets instant feedback.

## 2. Resume Intelligence Agent — `agents/intelligence.py`, `services/resume_parser.py`
- **Tools:** `pymupdf.extract_text` or `python_docx.extract_text` (including tables), `resume_parser.parse`, `candidate_store.match_email`
- Reads two-column PDFs (sidebar plus main column) in reading order, using the positions of text blocks.
- Splits the resume into sections by recognised headings (Summary, Skills, Experience, Education, Projects, Certifications, Achievements, and common synonyms)
- Name comes from the first header line that looks like 2–4 words. Email, phone and LinkedIn come from regular expressions.
- Experience entries are found from date ranges ("Jan 2020 – Present", "2018 - 2021"). Total years are calculated from the **merged** intervals, so overlapping jobs are not double-counted. If there is no Experience heading, job blocks are recovered from title-plus-year lines in other sections, and the total is marked *estimated*. If there are no dates at all, a stated "X years of experience" is used.
- Skills are matched against a taxonomy of 60+ skills with aliases (for example "k8s" is Kubernetes). Lookarounds prevent false matches: "Node.js" does not produce "JavaScript", and the word "go" does not produce Go. Tokens listed in the Skills section are also kept.
- Fields it cannot find stay empty and are listed in `missing_fields`. Nothing is invented. Scanned, empty or corrupt files fail cleanly with a clear message.

## 3. Job Analysis Agent — `agents/job_analysis.py`, `services/job_analyzer.py`
- Splits the description into blocks by headings: Requirements or Must have, Preferred or Nice to have, Responsibilities.
- Required skills are the recruiter's explicit list plus taxonomy skills found in the Requirements block. Preferred skills are found the same way and exclude anything already required.
- Minimum years come from the recruiter or from "N+ years". Education comes from the degree keywords.
- Results are cached by a SHA-256 hash of the job inputs (`criteria_cache.lookup`). Editing a job re-runs the analysis.

## 4. Candidate Matching Agent — `agents/matching.py`, `services/matcher.py`

```
score = 100 × (0.50·required_coverage + 0.15·preferred_coverage + 0.25·experience_alignment + 0.10·education_alignment)
experience_alignment = min(1, candidate_years / min_years)    (1.0 if no minimum)
education_alignment  = 1.0 meets level · 0.6 below · 0.5 unknown (flagged) · 1.0 none required
```

- Shows matched and missing required and preferred skills, with **evidence excerpts** (the resume line where each skill appears)
- Lists **uncertainties**, for example no employment dates, no education section, few skills or very short text
- Recommendation categories:
  - `strong_match` (score ≥ 75 and required coverage ≥ 70%)
  - `potential_match` (score ≥ 55)
  - `low_alignment`
  - `needs_review` (two or more uncertainties)
- There is no reject category.
- Inputs never include name, gender, age, religion, caste, photos or location.

## 5. Recruitment Decision Support Agent — `agents/decision.py`
- Writes a recruiter-facing summary (strengths, gaps and the number of points to verify) and moves the application to **Awaiting Review**
- Opens a `shortlist` approval request and notifies recruiters. It never changes status beyond review.

## 6. Interview Scheduling Agent — `agents/scheduling.py`
- Runs only after the recruiter approves the shortlist. The API enforces this.
- Builds a busy list from the interviewer's and the candidate's confirmed interviews, **and** from slots already proposed elsewhere (held tentatively)
- Proposes 3 slots, one per business day, between 10:00 and 18:00, using the requested duration
- Creates an `interviews` row with status `proposed` and an `interview` approval request. Nothing is booked until the recruiter confirms a slot. On confirmation the conflict check runs again.

## 7. Communication Agent — `agents/communication.py`
- **Draft mode** (`communication_agent`): renders the acknowledgement, interview invitation, follow-up or reminder template. It creates a `pending_approval` message and an approval request, and notifies the recruiter. It skips a second acknowledgement for the same application.
- **Dispatch mode** (`dispatch_agent`): refuses to send unless the approval status is `approved`. It writes an RFC-822 `.eml` file to `backend/data/outbox/`, which can be downloaded in the UI, and marks the message `sent` with provider `local_outbox`.

## Monitoring
Every run appears on the **AI Agent Monitor** page. It shows status, current task, workflow id, timestamps, tool invocations, a short summary, attempts, duration and error details. The summaries describe decisions. They are not private reasoning traces.
