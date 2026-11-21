# User guide

Sign in at http://localhost:5173 as `admin@hireflow.ai` with password `HireFlow@2026`.

## Modules
- **Dashboard**: shows the totals, the recruitment funnel, the pipeline by status, the top candidates awaiting review, upcoming interviews, an agent summary and recent activity. All figures come from the database.
- **Jobs**: create, edit, archive and reopen jobs. When you save a job, the Job Analysis Agent extracts its criteria. Open a job to see the structured criteria and its ranked applicants.
- **Candidates**: search by name, email, title or location and filter by skill, job, status or minimum years of experience. Open a profile to see four tabs:
  - **Assessments**: approve the shortlist, schedule an interview or change the status
  - **Profile**: experience timeline, education, projects, certifications and missing fields
  - **Resume**: PDF preview, or extracted text for DOCX files
  - **History**: past assessments, applications, interviews and emails
- **Resume Upload**: drag and drop several PDF or DOCX files and optionally choose a job. Each file shows its upload progress and then its extraction status (Queued, Extracting, Profile extracted, Duplicate or failed). Failed files can be retried.
- **AI Matching**: choose a job to see ranked candidates. Each assessment shows the score, the coverage bars, matching and missing skills, evidence, the explanation and any uncertainty. Tick 2–4 candidates and click **Compare**.
- **Recruitment Pipeline**: a board with nine columns. Drag cards between stages (recruiter or admin only).
- **Interviews**: choose a shortlisted candidate and click **Schedule**. The agent proposes three slots; click one to confirm it. You can also complete an interview with feedback, draft a reminder, propose new slots or cancel. A monthly calendar shows the bookings.
- **Communications**: drafts waiting for approval. You can edit the subject and body, then **Approve & send** or **Discard**. Sent messages can be downloaded as `.eml` files. The template cards and **New message** button create new drafts.
- **AI Agent Monitor**: cards for each of the seven agents, the workflow diagram, a filterable list of executions, a live event feed and a timeline for each workflow showing the tools it called.
- **Analytics**: applications over time, the funnel, candidates by job, recommendations, score distribution, interview statistics and conversion rates.
- **Settings**: your profile, password and notification preferences; organisation details; users (admin); platform and integration status; the audit log; and **Reset to sample data** (admin).

## Demonstration procedure (about 10 minutes)
1. **Log in** as the administrator.
2. **Create a job**: go to Jobs → New job, for example "Backend Engineer" with required skills *Python, FastAPI, PostgreSQL, Docker* and at least 3 years. Save it. The criteria card shows what the Job Analysis Agent extracted.
3. **Upload a resume**: click Upload resumes on the job page, or open Resume Upload and select the job. Drop `sample_resumes\Tara_Fernandes_Resume.pdf` and `Dev_Bhatia_Resume.docx`, then click Upload.
4. **Extraction**: watch the status change to *Profile extracted*. Click **View profile** and open the Profile tab to see the skills, experience timeline and education.
5. **Job analysis and the LangGraph workflow**: click **Agent timeline** under Recent uploads. Steps 5 and 6 are shown together there: Intake → Intelligence → Job Analysis → Matching → Decision Support → Communication, with every tool call.
6. **Matching results**: open AI Matching and select the job. Look at the ranked list and the explainable assessment.
7. **Recommendations**: read the Decision support summary, the uncertainties and the evidence.
8. **Approve the shortlist**: click **Approve shortlist**. The status changes to Shortlisted.
9. **Propose an interview**: click **Schedule interview** and then **Find available slots**. Go to Interviews and click a slot to confirm it.
10. **Generate the invitation**: go to Communications. The interview invitation is waiting for approval. Edit it if you want, then click **Approve & send** and download the `.eml` file.
11. **Agent timeline**: on the AI Agent Monitor, look at the executions list, the live feed and the workflow modal.
12. Optionally, try to upload the same file again (it is flagged as a duplicate) or upload a `.txt` file (it is rejected).
