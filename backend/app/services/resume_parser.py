"""Rule-based structured resume extraction (fully local).

Never invents data: any field that cannot be found is left empty and listed in `missing_fields`.
"""
import re
from datetime import date

from .skills import find_skills, normalize_skill

SECTION_ALIASES = {
    "summary": ["summary", "profile", "professional summary", "objective", "about me", "career objective"],
    "skills": ["skills", "technical skills", "core skills", "key skills", "technologies", "tech stack", "competencies"],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "employment",
        "work history",
        "career history",
    ],
    "education": ["education", "academic background", "qualifications", "academics"],
    "projects": ["projects", "key projects", "academic projects", "personal projects"],
    "certifications": ["certifications", "certificates", "licenses", "licenses & certifications"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "awards & achievements"],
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
    r"b\.?\s?sc|bachelor(?:'s)?|b\.?\s?c\.?\s?a|b\.?\s?com|diploma|associate)",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
BULLET_RE = re.compile(r"^\s*(?:[-•*▪●◦·]|\d+[.)])\s+")
MONTH_NUM = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def degree_level(text: str) -> int:
    t = (text or "").lower().replace(" ", "").replace(".", "")
    if any(k in t for k in ("phd", "doctorate")):
        return 4
    if any(k in t for k in ("master", "mtech", "msc", "mba", "mca")) or re.search(r"\bm\.?e\b", (text or "").lower()):
        return 3
    if any(k in t for k in ("bachelor", "btech", "bsc", "bca", "bcom", "degree", "graduate")) or re.search(
        r"\bb\.?e\b", (text or "").lower()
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


def _extract_name(header: list[str], text: str) -> str | None:
    for line in header[:6] or text.splitlines()[:6]:
        cand = line.strip()
        if not cand or EMAIL_RE.search(cand) or any(ch.isdigit() for ch in cand) or "|" in cand:
            continue
        words = cand.replace(",", " ").split()
        if 2 <= len(words) <= 4 and all(re.fullmatch(r"[A-Za-z][A-Za-z.'-]*", w) for w in words):
            if not _header_key(cand) and not find_skills(cand):
                return " ".join(w.capitalize() if w.isupper() or w.islower() else w for w in words)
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
    out: list[dict] = []
    for line in lines:
        text = _strip_bullet(line)
        if DEGREE_RE.search(text) or (out == [] and text):
            years = YEAR_RE.findall(text)
            parts = [p.strip() for p in re.split(r"\s*(?:\||,|—|–| - )\s*", text) if p.strip()]
            degree = next((p for p in parts if DEGREE_RE.search(p)), parts[0] if parts else text)
            inst = next((p for p in parts if p != degree and not YEAR_RE.fullmatch(p) and not YEAR_RE.search(p)), None)
            out.append({"degree": degree, "institution": inst, "year": years[-1] if years else None, "level": degree_level(degree)})
        elif out:
            out[-1].setdefault("details", []).append(text)
    return out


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
    for m in PHONE_RE.finditer(header_text or text[:600]):
        digits = re.sub(r"\D", "", m.group(0))
        if 10 <= len(digits) <= 13:
            phone = m.group(0).strip()
            break
    location = None
    for line in header:
        lm = re.search(r"(?:location|address)\s*[:\-]\s*([^|]+)", line, re.IGNORECASE)
        if lm:
            location = lm.group(1).strip()
            break

    experience, ranges = _parse_experience(sections.get("experience", []))
    total_years = _merge_years(ranges)
    stated = YEARS_EXP_RE.search(text)
    years_source = "employment dates"
    if total_years == 0 and stated:
        total_years = float(stated.group(1))
        years_source = "stated in resume"
    elif total_years == 0:
        years_source = "not determinable"

    skill_lines = sections.get("skills", [])
    skills = find_skills(text)
    for line in skill_lines:  # include explicit skills not in taxonomy
        body = line.split(":", 1)[-1]
        for token in re.split(r"[,;/|•]", body):
            tok = token.strip(" .-")
            if 1 < len(tok) <= 30 and not any(ch.isdigit() for ch in tok[:1]):
                canon = normalize_skill(tok)
                if canon not in skills and len(tok.split()) <= 3:
                    skills.append(canon)

    summary_lines = sections.get("summary", [])
    profile = {
        "full_name": _extract_name(header, text),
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
    profile["missing_fields"] = missing
    return profile
