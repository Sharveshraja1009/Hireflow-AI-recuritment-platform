"""Explainable, weighted, job-related candidate matching.

Only job-related signals are used: skills, years of relevant experience, education level.
No protected characteristics (name, gender, age, religion, caste, photo, etc.) are inputs.
The score is decision support for a recruiter - never an automatic rejection.
"""
from .resume_parser import degree_level
from .skills import normalize_skill, skill_in_text

WEIGHTS = {"required_skills": 0.50, "preferred_skills": 0.15, "experience": 0.25, "education": 0.10}

STRONG = "strong_match"
POTENTIAL = "potential_match"
REVIEW = "needs_review"
LOW = "low_alignment"

RECOMMENDATION_LABELS = {
    STRONG: "Recommended for shortlist",
    POTENTIAL: "Potential fit - review recommended",
    REVIEW: "Insufficient information - manual review",
    LOW: "Low alignment - recruiter judgement required",
}


def _norm_set(skills: list[str]) -> dict[str, str]:
    return {normalize_skill(s).lower(): normalize_skill(s) for s in skills}


def score_candidate(profile: dict, criteria: dict, raw_text: str = "") -> dict:
    cand = _norm_set(profile.get("skills") or [])
    req = _norm_set(criteria.get("required_skills") or [])
    pref = _norm_set(criteria.get("preferred_skills") or [])

    matched_req = [v for k, v in req.items() if k in cand]
    missing_req = [v for k, v in req.items() if k not in cand]
    matched_pref = [v for k, v in pref.items() if k in cand]
    missing_pref = [v for k, v in pref.items() if k not in cand]

    req_cov = len(matched_req) / len(req) if req else 1.0
    pref_cov = len(matched_pref) / len(pref) if pref else 1.0

    years = float(profile.get("total_experience_years") or 0)
    min_years = float(criteria.get("min_experience_years") or 0)
    exp_align = 1.0 if min_years <= 0 else min(1.0, years / min_years)

    edu_required = int(criteria.get("education_level") or degree_level(criteria.get("education") or ""))
    cand_edu = max([e.get("level") or degree_level(e.get("degree", "")) for e in profile.get("education") or []] or [0])
    if edu_required == 0:
        edu_align = 1.0
    elif cand_edu == 0:
        edu_align = 0.5  # unknown: neutral-ish, flagged as uncertainty
    else:
        edu_align = 1.0 if cand_edu >= edu_required else 0.6

    overall = 100 * (
        WEIGHTS["required_skills"] * req_cov
        + WEIGHTS["preferred_skills"] * pref_cov
        + WEIGHTS["experience"] * exp_align
        + WEIGHTS["education"] * edu_align
    )
    overall = round(overall, 1)

    evidence = []
    for skill in matched_req + matched_pref:
        snippet = skill_in_text(skill, raw_text) if raw_text else None
        evidence.append({"skill": skill, "type": "required" if skill in matched_req else "preferred", "excerpt": snippet})
    if years:
        evidence.append({"skill": "Experience", "type": "experience",
                         "excerpt": f"{years} years derived from {profile.get('experience_source', 'resume')}"})

    uncertainties = []
    missing_fields = profile.get("missing_fields") or []
    if "experience" in missing_fields or profile.get("experience_source") == "not determinable":
        uncertainties.append("Employment dates could not be determined; experience alignment may be understated.")
    if "employment date ranges" in missing_fields:
        uncertainties.append("Roles list single years rather than date ranges; total experience is an estimate.")
    if "education" in missing_fields and edu_required:
        uncertainties.append("No education section found; education alignment is unverified.")
    if len(cand) < 3:
        uncertainties.append("Very few skills were extracted; the resume format may hide relevant skills.")
    if raw_text and len(raw_text) < 400:
        uncertainties.append("Resume text is very short; extraction may be incomplete.")
    if not req:
        uncertainties.append("Job has no clearly defined required skills; skill coverage is not meaningful.")

    if len(uncertainties) >= 2:
        rec = REVIEW
    elif overall >= 75 and req_cov >= 0.7:
        rec = STRONG
    elif overall >= 55:
        rec = POTENTIAL
    else:
        rec = LOW

    parts = [
        f"Covers {len(matched_req)} of {len(req)} required skills ({req_cov:.0%})" if req else "No required skills defined",
        f"{len(matched_pref)} of {len(pref)} preferred skills" if pref else "no preferred skills defined",
        f"{years:g} years of experience against a {min_years:g}-year requirement" if min_years else f"{years:g} years of experience (no minimum set)",
    ]
    explanation = "; ".join(parts) + "."
    if missing_req:
        explanation += f" Gaps in required skills: {', '.join(missing_req[:6])}."
    explanation += " This score is decision support only; the recruiter makes the final decision."

    return {
        "overall_score": overall,
        "required_coverage": round(req_cov, 3),
        "preferred_coverage": round(pref_cov, 3),
        "experience_alignment": round(exp_align, 3),
        "education_alignment": round(edu_align, 3),
        "matched_required": matched_req,
        "matched_preferred": matched_pref,
        "missing_required": missing_req,
        "missing_preferred": missing_pref,
        "evidence": evidence,
        "uncertainties": uncertainties,
        "explanation": explanation,
        "recommendation": rec,
        "recommendation_label": RECOMMENDATION_LABELS[rec],
        "scoring_weights": WEIGHTS,
    }
