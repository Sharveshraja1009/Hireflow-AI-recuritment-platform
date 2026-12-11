# Scoring method

The candidate score is a transparent weighted sum. Nothing is hidden; every number below can be
shown to a hiring manager.

## 1. Parse the resume (never invent data)

Raw text is split into sections (summary, skills, experience, education, projects,
certifications, achievements) using a large alias table for section headers. For each field:

- **Contact details** - email, phone, LinkedIn, location via targeted patterns.
- **Skills** - matched against a canonical taxonomy (aliases folded, e.g. `js` -> `JavaScript`,
  `k8s` -> `Kubernetes`), plus any explicit skills listed in a Skills section.
- **Experience** - employment date ranges are parsed and merged so overlapping roles are not
  double-counted; total years come from real dates where possible, otherwise from listed years or
  a stated "X years of experience", with the source recorded.
- **Education** - degree and institution per entry, mapped to a level (Diploma=1, Bachelor=2,
  Master=3, PhD=4).

Any field that cannot be found is left empty and added to `missing_fields`. The parser never
guesses.

## 2. Turn the job description into criteria

Required and preferred skills, minimum years, and required education are extracted from the job
text (recognising "Requirements", "Preferred", "Nice to have" headers). Recruiter-supplied values
override anything auto-detected.

## 3. Weighted score (0-100)

```
score = 100 * ( 0.50 * required_coverage
              + 0.15 * preferred_coverage
              + 0.25 * experience_alignment
              + 0.10 * education_alignment )
```

- **required_coverage** = matched required skills / total required skills.
- **preferred_coverage** = matched preferred skills / total preferred skills.
- **experience_alignment** = `min(1, candidate_years / minimum_years)`; `1.0` when no minimum is set.
- **education_alignment** = `1.0` if the candidate meets/exceeds the required level, `0.6` if below,
  `0.5` if their education could not be determined (neutral, and flagged), `1.0` if the role sets no
  requirement.

## 4. Evidence and uncertainty

- Each matched skill is paired with the actual resume line it was found on.
- Uncertainties are raised when employment dates are missing, only single years are listed, no
  education section is found, very few skills were extracted, or the resume text is suspiciously
  short. These make the result honest rather than overconfident.

## 5. Recommendation band

| Condition | Label |
|---|---|
| 2+ uncertainties | Insufficient information - manual review |
| score >= 75 and required_coverage >= 0.70 | Recommended for shortlist |
| score >= 55 | Potential fit - review recommended |
| otherwise | Low alignment - recruiter judgement required |

A candidate is **never** automatically rejected. The lowest band still asks for recruiter judgement.

## Fairness

Only job-related signals (skills, experience, education) are scored. Name, gender, age, religion,
nationality, marital status, and photos are never used as inputs. Because the weights are fixed and
the evidence is attached, every decision is auditable and can be explained to a candidate.
