"""Rule-based job description analysis -> structured job criteria."""
import re

from .resume_parser import BULLET_RE, DEGREE_RE, degree_level
from .skills import find_skills, normalize_skill

REQ_HEADERS = ("requirements", "required", "must have", "must-have", "qualifications", "what you need", "required skills")
PREF_HEADERS = ("preferred", "nice to have", "nice-to-have", "bonus", "good to have", "plus", "preferred skills")
RESP_HEADERS = ("responsibilities", "what you'll do", "what you will do", "role", "key responsibilities", "duties")
MIN_EXP_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years|yrs)", re.IGNORECASE)


def _classify_header(line: str) -> str | None:
    clean = line.strip().rstrip(":").strip().lower()
    if len(clean) > 45:
        return None
    if any(clean.startswith(h) for h in PREF_HEADERS):
        return "preferred"
    if any(clean.startswith(h) for h in RESP_HEADERS):
        return "responsibilities"
    if any(clean.startswith(h) for h in REQ_HEADERS):
        return "required"
    return None


def analyze_job(description: str, required: list[str] | None = None, preferred: list[str] | None = None,
                min_years: float | None = None, education: str | None = None, title: str = "") -> dict:
    blocks: dict[str, list[str]] = {"general": [], "required": [], "preferred": [], "responsibilities": []}
    current = "general"
    for raw in description.splitlines():
        line = raw.strip()
        if not line:
            continue
        kind = _classify_header(line)
        if kind:
            current = kind
            continue
        blocks[current].append(line)

    req_text = "\n".join(blocks["required"])
    pref_text = "\n".join(blocks["preferred"])
    general_text = "\n".join(blocks["general"] + blocks["responsibilities"])

    explicit_req = [normalize_skill(s) for s in (required or []) if s.strip()]
    explicit_pref = [normalize_skill(s) for s in (preferred or []) if s.strip()]
    req = list(dict.fromkeys(explicit_req + find_skills(req_text)))
    if not req:  # no "Requirements" block: use skills mentioned anywhere (title + body)
        req = find_skills(f"{title}\n{general_text}")
    pref = [s for s in dict.fromkeys(explicit_pref + find_skills(pref_text)) if s not in req]

    sources = []
    if explicit_req or explicit_pref:
        sources.append("recruiter-defined skills")
    sources.append("job description text")

    years = min_years
    if not years:
        m = MIN_EXP_RE.search(req_text) or MIN_EXP_RE.search(description)
        years = float(m.group(1)) if m else 0.0

    edu = education
    if not edu:
        for line in (req_text + "\n" + description).splitlines():
            if DEGREE_RE.search(line):
                edu = BULLET_RE.sub("", line).strip()[:200]
                break

    responsibilities = [BULLET_RE.sub("", r).strip() for r in blocks["responsibilities"]][:12]
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(blocks["general"]).strip())
    summary = " ".join(sentences[:2]).strip() or f"{title} role."

    return {
        "required_skills": req,
        "preferred_skills": pref,
        "min_experience_years": float(years or 0),
        "education": edu,
        "education_level": degree_level(edu or ""),
        "responsibilities": responsibilities,
        "summary": summary,
        "sources": sources,
    }
