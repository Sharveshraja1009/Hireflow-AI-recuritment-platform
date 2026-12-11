# Worked example

**Job** (`job.txt`):

```
Senior Backend Engineer

Requirements:
5+ years of experience. Strong Python and PostgreSQL. REST APIs. Docker.
Bachelor's degree in Computer Science.

Preferred:
AWS, Kubernetes, FastAPI.
```

**Command:**

```bash
python scripts/screen.py --job job.txt --resumes ./resumes --format md
```

**Extracted criteria:** required = Python, PostgreSQL, REST APIs, Docker · preferred = AWS,
Kubernetes, FastAPI · minimum = 5 years · education = Bachelor's (CS).

**Result (abridged):**

| # | Candidate | Score | Recommendation | Required coverage | Experience |
|---|-----------|------:|----------------|-------------------|------------|
| 1 | Asha Rahman | 95 | Recommended for shortlist | 100% | 10.5y |
| 2 | Liam Chen | 25 | Low alignment - recruiter judgement required | 0% | 3y |

For Asha, the detail block lists:

- **Matched required:** Python, PostgreSQL, REST APIs, Docker
- **Matched preferred:** FastAPI, AWS
- Explanation: "Covers 4 of 4 required skills (100%); 2 of 3 preferred skills; 10.5 years of
  experience against a 5-year requirement. This score is decision support only; the recruiter makes
  the final decision."

Liam scores low only on **job-related** grounds (none of the four required backend skills, 3 years
vs. a 5-year minimum) - not on anything about who he is. The output invites recruiter judgement
rather than rejecting him.
