"""Rule-based structured resume extraction (fully local).

Never invents data: any field that cannot be found is left empty and listed in `missing_fields`.
"""
import re
from datetime import date

from .skills import find_skills, normalize_skill

SECTION_ALIASES = {
    "summary": ["summary", "profile", "professional summary", "objective", "about me", "career objective", "profile summary",
                "career summary", "professional profile", "about"],
    "skills": ["skills", "technical skills", "core skills", "key skills", "technologies", "tech stack", "competencies",
               "core competencies", "skill set", "skillset", "soft skills", "areas of expertise", "expertise", "it skills",
               "computer skills", "professional skills", "key competencies", "strengths"],
    "experience": [
        "experience", "work experience", "professional experience", "employment history", "employment", "work history",
        "career history", "internships", "internship", "internship experience", "work profile", "professional background",
        "relevant experience", "experience summary",
    ],
    "education": ["education", "academic background", "qualifications", "academics", "educational qualification",
                  "educational qualifications", "academic qualification", "academic qualifications", "academic details",
                  "education & training", "education and training"],
    "projects": ["projects", "key projects", "academic projects", "personal projects", "project experience", "major projects"],
    "certifications": ["certifications", "certificates", "licenses", "licenses & certifications", "certification", "courses",
                       "training", "trainings & certifications"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "awards & achievements", "honours"],
    # recognised but not scored - stops their lines leaking into other sections
    "other": ["languages", "languages known", "interests", "hobbies", "hobbies & interests", "personal details",
              "personal information", "personal profile", "declaration", "references", "extra-curricular activities",
              "extracurricular activities", "volunteering", "contact", "contact details", "reference"],
}
_HEADER_LOOKUP = {alias: key for key, aliases in SECTION_ALIASES.items() for alias in aliases}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?)?\d{3,5}[\s-]?\d{3,5}")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?", re.IGNORECASE)
MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
DATE_RANGE_RE = re.compile(
    rf"(?:(?P<m1>{MONTHS})[a-z]*\.?\s+)?(?P<y1>(?:19|20)\d{{2}})\s*(?:-|–|—|to)\s*"
    rf"(?:(?:(?P<m2>{MONTHS})[a-z]*\.?\s+)?(?P<y2>(?:19|20)\d{{2}})|(?P<present>present|current|now|till date))",
    re.IGNORECASE,
)
YEARS_EXP_RE = re.compile(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years|yrs)\b(?:\s+of)?(?:\s+\w+){0,3}\s+experience", re.IGNORECASE)
DEGREE_RE = re.compile(
    r"\b(ph\.?d|doctorate|m\.?\s?tech|m\.?\s?e\b|m\.?\s?sc|master(?:'s)?|mba|m\.?\s?c\.?\s?a|b\.?\s?tech|b\.?\s?e\b|"
    r"b\.?\s?sc|bachelor(?:'s)?|b\.?\s?c\.?\s?a|b\.?\s?com|m\.?\s?com|bba|b\.?\s?a\b|m\.?\s?a\b|diploma|associate degree|"
    r"higher secondary|hsc|sslc|class (?:x|xii|10|12)\b)",
    re.IGNORECASE,
)
INSTITUTION_RE = re.compile(r"\b(college|university|school|institute|academy|polytechnic|iit|nit)\b", re.IGNORECASE)
TITLE_WORDS = re.compile(
    r"\b(engineer|developer|executive|manager|analyst|intern|lead|leader|specialist|consultant|associate|officer|"
    r"administrator|admin|designer|assistant|coordinator|architect|scientist|representative|supervisor|director|"
    r"head|trainee|technician|accountant|clerk|agent|tele\s?caller|telecalling|recruiter|teacher|lecturer|process)\b",
    re.IGNORECASE,
)
NAME_STOPWORDS = {
    "abilities", "ability", "skills", "skill", "management", "communication", "summary", "profile", "resume",
    "curriculum", "vitae", "objective", "experience", "education", "contact", "details", "projects", "languages",
    "interests", "hobbies", "strengths", "references", "professional", "career", "personal", "technical", "team",
    "problem-solving", "solving", "customer", "service", "india",
}
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
BULLET_RE = re.compile(r"^\s*(?:[-•*▪●◦·]|\d+[.)])\s+")
MONTH_NUM = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def degree_level(text: str) -> int:
    t = (text or "").lower().replace(" ", "").replace(".", "")
    if any(k in t for k in ("phd", "doctorate")):
        return 4
    if any(k in t for k in ("master", "mtech", "msc", "mba", "mca")) or re.search(r"\bm\.?e\b", (text or "").lower()):
        return 3
    low = (text or "").lower()
    if re.search(r"\bm\.?\s?a\b|\bm\.?\s?com\b", low):
        return 3
    if any(k in t for k in ("bachelor", "btech", "bsc", "bca", "bcom", "bba", "degree", "graduate")) or re.search(
        r"\bb\.?e\b|\bb\.?\s?a\b", low
    ):
        return 2
    if any(k in t for k in ("diploma", "associate")):
        return 1
    return 0


def _header_key(line: str) -> str | None:
    clean = re.sub(r"[:\-–—_=#*|]+$", "", line.strip()).strip().lower()
    clean = re.sub(r"^[#*\s]+", "", clean)
    if len(clean) > 40:
        return None
    return _HEADER_LOOKUP.get(clean)


def split_sections(text: str) -> tuple[list[str], dict[str, list[str]]]:
    header: list[str] = []
    sections: dict[str, list[str]] = {}
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        key = _header_key(line)
        if key:
            current = key
            sections.setdefault(key, [])
            continue
        if current is None:
            header.append(line)
        else:
            sections[current].append(line)
    return header, sections


def _strip_bullet(line: str) -> str:
    return BULLET_RE.sub("", line).strip()


def _looks_like_name(line: str, allow_single: bool = False) -> bool:
    cand = line.strip()
    if not cand or EMAIL_RE.search(cand) or any(ch.isdigit() for ch in cand) or "|" in cand or ":" in cand:
        return False
    if cand.endswith((".", ",", "&")):
        return False
    words = cand.replace(",", " ").split()
    if not (1 if allow_single else 2) <= len(words) <= 4:
        return False
    if not all(re.fullmatch(r"[A-Za-z][A-Za-z.'-]*", w) for w in words):
        return False
    if any(w.lower().strip(".") in NAME_STOPWORDS for w in words) or TITLE_WORDS.search(cand):
        return False
    return not _header_key(cand) and not find_skills(cand)


def _tidy_name(line: str) -> str:
    words = line.replace(",", " ").split()
    return " ".join(w.capitalize() if w.isupper() or w.islower() else w for w in words)


def _extract_name(header: list[str], text: str, email: str | None = None) -> str | None:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    local = re.sub(r"[^a-z]", "", (email or "").split("@")[0].lower())
    # 1) a line whose first word matches the start of the email address (strongest signal)
    if local:
        for ln in lines:
            if _looks_like_name(ln, allow_single=True):
                first = re.sub(r"[^a-z]", "", ln.split()[0].lower())
                if len(first) >= 3 and local.startswith(first[:5]):
                    return _tidy_name(ln)
    # 2) the top of the document
    for ln in header[:6] or lines[:6]:
        if _looks_like_name(ln):
            return _tidy_name(ln)
    # 3) lines next to the email (two-column layouts often put contact details in a sidebar)
    if email:
        idx = next((i for i, ln in enumerate(lines) if email in ln), None)
        if idx is not None:
            for ln in lines[max(0, idx - 4): idx][::-1] + lines[idx + 1: idx + 3]:
                if _looks_like_name(ln):
                    return _tidy_name(ln)
    return None


def _month(m: str | None, default: int) -> int:
    return MONTH_NUM.get((m or "")[:3].lower(), default)


def _parse_range(match: re.Match) -> tuple[date, date]:
    today = date.today()
    start = date(int(match.group("y1")), _month(match.group("m1"), 1), 1)
    if match.group("present"):
        end = date(today.year, today.month, 1)
    else:
        end = date(int(match.group("y2")), _month(match.group("m2"), 12), 1)
    if end < start:
        start, end = end, start
    return start, end


def _merge_years(ranges: list[tuple[date, date]]) -> float:
    if not ranges:
        return 0.0
    ranges = sorted(ranges)
    merged = [list(ranges[0])]
    for s, e in ranges[1:]:
        if s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    months = sum((e.year - s.year) * 12 + (e.month - s.month) + 1 for s, e in merged)
    return round(months / 12, 1)


def _parse_experience(lines: list[str]) -> tuple[list[dict], list[tuple[date, date]]]:
    entries: list[dict] = []
    ranges: list[tuple[date, date]] = []
    current: dict | None = None
    for line in lines:
        m = DATE_RANGE_RE.search(line)
        if m and not BULLET_RE.match(line):
            start, end = _parse_range(m)
            ranges.append((start, end))
            head = (line[: m.start()] + line[m.end() :]).strip(" |,()-–—")
            parts = [p.strip(" ()") for p in re.split(r"\s*(?:\||—|–| - | at |,)\s*", head) if p.strip(" ()")]
            current = {
                "title": parts[0] if parts else head,
                "company": parts[1] if len(parts) > 1 else None,
                "period": m.group(0),
                "start": start.isoformat(),
                "end": None if m.group("present") else end.isoformat(),
                "current": bool(m.group("present")),
                "highlights": [],
            }
            entries.append(current)
        elif current is not None:
            current["highlights"].append(_strip_bullet(line))
        else:
            current = {"title": _strip_bullet(line), "company": None, "period": None, "highlights": []}
            entries.append(current)
    return entries, ranges


def _parse_education(lines: list[str]) -> list[dict]:
    """Group education lines into entries. Handles one-line entries ("B.Tech CS | Univ | 2018") and
    stacked layouts (institution / year / degree / location on separate lines)."""
    out: list[dict] = []
    cur: dict | None = None

    def new_entry() -> dict:
        e = {"degree": None, "institution": None, "year": None, "level": 0}
        out.append(e)
        return e

    for line in lines:
        text = _strip_bullet(line)
        is_degree = bool(DEGREE_RE.search(text))
        is_inst = bool(INSTITUTION_RE.search(text))
        years = YEAR_RE.findall(text)
        if is_degree and re.search(r"\||,| - |—|–", text) and (is_inst or years):
            parts = [p.strip() for p in re.split(r"\s*(?:\||,|—|–| - )\s*", text) if p.strip()]
            degree = next((p for p in parts if DEGREE_RE.search(p)), parts[0])
            inst = next((p for p in parts if p != degree and not YEAR_RE.search(p)), None)
            cur = new_entry()
            cur.update(degree=degree, institution=inst, year=years[-1] if years else None)
        elif is_degree:
            if cur is None or cur["degree"]:
                cur = new_entry()
            cur["degree"] = text
            if years:
                cur["year"] = years[-1]
        elif is_inst:
            if cur is None or cur["institution"]:
                cur = new_entry()
            cur["institution"] = text
            if years:
                cur["year"] = years[-1]
        elif years and len(text) <= 12 and cur is not None and not cur["year"]:
            cur["year"] = years[-1]
        elif cur is None and text:
            cur = new_entry()
            cur["degree"] = text
        elif cur is not None:
            cur.setdefault("details", []).append(text)
    for e in out:
        e["degree"] = e["degree"] or e["institution"] or ""
        e["level"] = degree_level(e["degree"])
    return [e for e in out if e["degree"]]


def _is_job_line(lines: list[str], i: int) -> bool:
    text = _strip_bullet(lines[i])
    near = " ".join(lines[i: i + 3])
    return bool(TITLE_WORDS.search(text) and not DEGREE_RE.search(text) and not INSTITUTION_RE.search(text)
                and len(text) <= 80 and not BULLET_RE.match(lines[i]) and not text.endswith((".", ","))
                and YEAR_RE.search(near))


def _find_jobs(lines: list[str]) -> tuple[list[dict], int | None]:
    """Fallback for resumes without a recognisable 'Experience' heading: find job-title lines
    with a year or date range on the same or next lines. Returns (entries, index of first job line)."""
    entries: list[dict] = []
    first_idx = None
    skip: set[int] = set()
    for i in range(len(lines)):
        if i in skip:
            continue
        text = _strip_bullet(lines[i])
        if _is_job_line(lines, i):
            first_idx = i if first_idx is None else first_idx
            near = " ".join(lines[i: i + 3])
            rng = DATE_RANGE_RE.search(near)
            years = YEAR_RE.findall(near)
            company = None
            for j in range(i + 1, min(i + 3, len(lines))):
                n = _strip_bullet(lines[j])
                if YEAR_RE.fullmatch(n.strip()) or DATE_RANGE_RE.fullmatch(n.strip()):
                    skip.add(j)
                    continue
                if not BULLET_RE.match(lines[j]) and not _is_job_line(lines, j) and len(n) <= 90:
                    company = re.split(r"\s+[–—\-|]\s+|\s*�\s*", n)[0].strip()
                    skip.add(j)
                break
            entries.append({"title": text, "company": company, "period": rng.group(0) if rng else (years[0] if years else None),
                            "start": None, "end": None, "current": bool(rng and rng.group("present")), "highlights": [],
                            "_year": int(years[0]) if years else None, "_range": _parse_range(rng) if rng else None})
        elif entries and text and not YEAR_RE.fullmatch(text.strip()):
            entries[-1]["highlights"].append(text)
    return entries, first_idx


def _parse_projects(lines: list[str]) -> list[dict]:
    projects: list[dict] = []
    for line in lines:
        if BULLET_RE.match(line) and projects:
            projects[-1]["description"] = (projects[-1].get("description", "") + " " + _strip_bullet(line)).strip()
        else:
            text = _strip_bullet(line)
            name, _, desc = text.partition(":")
            if not desc:
                name, _, desc = text.partition(" - ")
            projects.append({"name": name.strip(), "description": desc.strip()})
    for p in projects:
        p["technologies"] = find_skills(f"{p['name']} {p.get('description', '')}")
    return projects


def parse_resume(text: str) -> dict:
    """Return structured profile dict extracted from raw resume text."""
    header, sections = split_sections(text)
    header_text = "\n".join(header)
    email = EMAIL_RE.search(header_text) or EMAIL_RE.search(text)
    linkedin = LINKEDIN_RE.search(text)
    phone = None
    for chunk in (header_text, text):
        for m in PHONE_RE.finditer(chunk or ""):
            digits = re.sub(r"\D", "", m.group(0))
            if 10 <= len(digits) <= 13 and not re.fullmatch(r"((19|20)\d{2})+", digits):
                phone = m.group(0).strip()
                break
        if phone:
            break
    location = None
    for line in header:
        lm = re.search(r"(?:location|address)\s*[:\-]\s*([^|]+)", line, re.IGNORECASE)
        if lm:
            location = lm.group(1).strip()
            break

    experience, ranges = _parse_experience(sections.get("experience", []))
    total_years = _merge_years(ranges)
    years_source = "employment dates"
    if not experience:
        # No usable Experience section: recover job blocks that were absorbed by other sections.
        for key in ("education", "other", "summary", "achievements"):
            sec = sections.get(key, [])
            jobs, idx = _find_jobs(sec)
            if jobs:
                sections[key] = sec[:idx]
                experience.extend(jobs)
        if not experience:
            jobs, idx = _find_jobs(header)
            if jobs:
                header = header[:idx]
                experience.extend(jobs)
        if experience:
            total_years = _merge_years([j["_range"] for j in experience if j.get("_range")])
            if total_years == 0:
                yrs = [j["_year"] for j in experience if j.get("_year")]
                if yrs:
                    total_years = float(max(1, min(date.today().year, max(yrs)) - min(yrs)))
                    years_source = "estimated from listed years"
        for j in experience:
            j.pop("_year", None)
            r = j.pop("_range", None)
            if r:
                j["start"], j["end"] = r[0].isoformat(), None if j["current"] else r[1].isoformat()
    stated = YEARS_EXP_RE.search(text)
    if total_years == 0 and stated:
        total_years = float(stated.group(1))
        years_source = "stated in resume"
    elif total_years == 0:
        years_source = "not determinable"

    skill_lines = sections.get("skills", [])
    skills = find_skills(text)
    for line in skill_lines:  # include explicit skills not in taxonomy
        body = line.split(":", 1)[-1]
        for token in re.split(r"[,;/|•()]", body):
            tok = token.strip(" .-&*·")
            if not (1 < len(tok) <= 30) or tok[:1].isdigit() or not re.search(r"[A-Za-z]{2}", tok):
                continue
            if _header_key(tok) or (tok.isupper() and " " not in tok and len(tok) > 4):
                continue  # stray section labels such as "LANGUAGES"
            canon = normalize_skill(tok)
            if canon.lower() not in [x.lower() for x in skills] and len(tok.split()) <= 4:
                skills.append(canon)

    summary_lines = sections.get("summary", [])
    profile = {
        "full_name": _extract_name(header, text, email.group(0) if email else None),
        "email": email.group(0) if email else None,
        "phone": phone,
        "location": location,
        "linkedin": linkedin.group(0) if linkedin else None,
        "headline": experience[0]["title"] if experience else None,
        "summary": " ".join(_strip_bullet(s) for s in summary_lines) or None,
        "skills": skills,
        "experience": experience,
        "education": _parse_education(sections.get("education", [])),
        "projects": _parse_projects(sections.get("projects", [])),
        "certifications": [_strip_bullet(c) for c in sections.get("certifications", [])],
        "achievements": [_strip_bullet(a) for a in sections.get("achievements", [])],
        "total_experience_years": total_years,
        "experience_source": years_source,
    }
    missing = [
        f
        for f in ("full_name", "email", "phone", "summary", "skills", "experience", "education")
        if not profile.get(f)
    ]
    if years_source == "estimated from listed years":
        missing.append("employment date ranges")
    profile["missing_fields"] = missing
    return profile
