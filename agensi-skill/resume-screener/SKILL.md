---
name: resume-screener
description: Screens and ranks candidate resumes against a job description and returns an explainable 0-100 score for each, with the evidence behind every match, stated uncertainties, and a recommendation. Use it when you need to shortlist, rank, triage, or compare resumes/CVs for a role - runs fully offline with no API keys, and scores only on job-related signals (skills, experience, education), never on name, gender, age, or other protected traits.
when_to_use: The user has one or more resumes/CVs and a job description (or a list of required skills) and wants them parsed, scored, ranked, shortlisted, or compared.
argument-hint: --job <job.txt> --resumes <folder-or-files> [--required Python,SQL] [--min-years 3] [--top 10]
allowed-tools: Bash, Read, Write
---

# Resume Screener

Deterministic, explainable candidate screening. Give it a job description and a batch of
resumes; it returns a ranked shortlist where every score can be defended to a hiring manager.

**What makes it different**
- **Explainable, not a black box.** Every score decomposes into skills / experience / education,
  with the exact resume line that proves each matched skill.
- **Offline and private.** Pure Python standard library for the core logic. No API keys, no
  network calls, no resume data ever leaves the machine.
- **Fair by construction.** Scores use only job-related signals. Name, gender, age, photo,
  religion and similar attributes are never inputs.
- **Honest about gaps.** It never invents data. Anything it cannot read from a resume is left
  blank and surfaced as a stated uncertainty, so a weak parse never masquerades as a weak candidate.
- **Decision support, never auto-reject.** It ranks and recommends; a human makes every final call.

## When to use this skill

Use it whenever the user has **resumes/CVs plus a role** and wants to shortlist, rank, triage,
score, or compare candidates. Typical asks: "rank these 40 resumes for this job description",
"who are my top 5 for this role and why", "does this candidate meet the requirements".

Do **not** use it to make a hiring or rejection decision on its own - its output is an input to a
recruiter, not a verdict.

## How to run it

The engine is bundled under `scripts/`. From the skill directory:

```bash
# Score every resume in a folder against a job description
python scripts/screen.py --job job.txt --resumes ./resumes

# Point at individual files, keep the top 5, output Markdown
python scripts/screen.py --job job.txt --resumes cv1.pdf cv2.docx cv3.txt --top 5 --format md

# Enforce an explicit skill list and minimum experience, emit JSON for downstream use
python scripts/screen.py --job job.txt --resumes ./resumes \
    --required Python,SQL,AWS --preferred FastAPI,Docker --min-years 3 --format json --out shortlist.json
```

**Inputs**
- `--job <file>` or `--job-text "<string>"` - the job description. Required/preferred skills,
  minimum years, and education are auto-extracted from it, and can be overridden with the flags below.
- `--resumes <paths...>` - one or more files and/or folders. Supported: `.txt`, `.md` (no extra
  deps); `.pdf` (needs `pip install pymupdf`); `.docx` (needs `pip install python-docx`).
- Optional overrides: `--required`, `--preferred` (comma-separated), `--min-years`, `--education`,
  `--title`, `--top N`, `--format md|json`, `--out <file>`.

**Output** - a ranked shortlist. For each candidate: the overall 0-100 score and its sub-scores,
matched vs. missing required/preferred skills, the evidence line for each match, years of
experience, stated uncertainties, and a recommendation label.

## How the score works

Weighted and fixed, so results are reproducible and auditable:

| Signal | Weight |
|---|---|
| Required skill coverage | 50% |
| Preferred skill coverage | 15% |
| Experience vs. minimum | 25% |
| Education level vs. required | 10% |

Recommendation bands: **Recommended for shortlist** (score >= 75 and >= 70% of required skills),
**Potential fit** (>= 55), **Low alignment** (below that), or **Insufficient information - manual
review** when two or more uncertainties make the score unreliable. Full method, including how
experience is derived and how unknown education is handled, is in
[`references/scoring-method.md`](references/scoring-method.md). A worked example is in
[`references/example.md`](references/example.md).

## Guardrails to preserve when using this skill

- Present the output as **decision support**, not a decision. Always surface the uncertainties.
- Never add protected characteristics (name-based inference, gender, age, nationality, photo) as
  scoring inputs.
- If a resume parses poorly (few skills, no dates), say so - do not let a parsing failure read as a
  weak candidate.
