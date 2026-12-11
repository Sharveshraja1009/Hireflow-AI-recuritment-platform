# Resume Screener (Agensi skill)

Offline, explainable resume screening for AI coding agents. Give it a job description and a batch
of resumes; get back a ranked shortlist where every 0-100 score decomposes into skills,
experience, and education, with the exact resume line behind each matched skill, stated
uncertainties, and a recommendation.

- **No API keys, no network calls.** Core logic is pure Python standard library; resume data stays
  on the machine.
- **Fair by design.** Scores use only job-related signals - never name, gender, age, or photo.
- **Decision support, never auto-reject.** Output is an input to a recruiter, not a verdict.

## Install (as an agent skill)

Unzip into your agent's skills directory, e.g. `~/.claude/skills/resume-screener/`, then ask your
agent to screen resumes for a role. See [`SKILL.md`](SKILL.md) for the full instructions and
[`references/scoring-method.md`](references/scoring-method.md) for the exact method.

## Run directly

```bash
python scripts/screen.py --job job.txt --resumes ./resumes --top 10
```

Supported resume formats: `.txt`, `.md` (no dependencies); `.pdf` (`pip install pymupdf`);
`.docx` (`pip install python-docx`).

## Authorship

Original work by `<your name>`, adapted from the author's own HireFlow AI recruitment engine.
Distributed via the Agensi marketplace. Not affiliated with any job board or ATS.
