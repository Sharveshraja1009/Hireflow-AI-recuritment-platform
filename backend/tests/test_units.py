"""Unit tests for deterministic agent logic (no HTTP)."""
from app.services.job_analyzer import analyze_job
from app.services.matcher import LOW, STRONG, score_candidate
from app.services.resume_parser import degree_level, parse_resume
from app.services.skills import find_skills

RESUME = """Jane Example
jane.example@example.com | +91 98000 12345 | Location: Pune
Summary
Backend developer with Python and Django.
Skills
Python, Django, PostgreSQL, Docker, Kubernetes
Experience
Senior Developer | Acme Corp | Jan 2019 - Dec 2022
- Built Django REST APIs
Developer | Beta Ltd | Jan 2016 - Dec 2018
- Maintained PostgreSQL
Education
B.Tech Computer Science | Example University | 2015
Certifications
- Certified Scrum Master
"""


def test_parse_resume_structured_fields():
    p = parse_resume(RESUME)
    assert p["full_name"] == "Jane Example"
    assert p["email"] == "jane.example@example.com"
    assert p["phone"]
    assert p["location"] == "Pune"
    assert {"Python", "Django", "PostgreSQL", "Docker", "Kubernetes"} <= set(p["skills"])
    assert len(p["experience"]) == 2 and p["experience"][0]["company"] == "Acme Corp"
    assert p["total_experience_years"] == 7.0
    assert p["education"][0]["level"] == 2
    assert p["certifications"] == ["Certified Scrum Master"]
    assert p["missing_fields"] == []


def test_parse_resume_does_not_invent_missing_data():
    p = parse_resume("Some random text without structure about cooking recipes and gardening tips.")
    assert p["email"] is None and p["phone"] is None
    assert p["experience"] == [] and p["total_experience_years"] == 0
    assert "email" in p["missing_fields"] and "experience" in p["missing_fields"]


def test_skill_detection_avoids_false_positives():
    assert "JavaScript" not in find_skills("We use Node.js and React")
    assert "Node.js" in find_skills("We use Node.js and React")
    assert "Go" not in find_skills("Ready to go the extra mile")


def test_job_analysis_extracts_criteria():
    a = analyze_job("Intro.\n\nRequirements:\n- 4+ years\n- Python, SQL\n- Bachelor's degree\n\nNice to have:\n- Docker\n\n"
                    "Responsibilities:\n- Build pipelines")
    assert a["required_skills"] == ["Python", "SQL"]
    assert a["preferred_skills"] == ["Docker"]
    assert a["min_experience_years"] == 4
    assert a["education_level"] == 2
    assert a["responsibilities"] == ["Build pipelines"]


def test_matching_scores_are_explainable_and_weighted():
    p = parse_resume(RESUME)
    crit = {"required_skills": ["Python", "Django", "PostgreSQL"], "preferred_skills": ["Docker", "AWS"],
            "min_experience_years": 5, "education_level": 2}
    r = score_candidate(p, crit, RESUME)
    assert r["required_coverage"] == 1.0
    assert r["preferred_coverage"] == 0.5
    assert r["experience_alignment"] == 1.0
    assert r["overall_score"] == 92.5  # 50 + 7.5 + 25 + 10
    assert r["recommendation"] == STRONG
    assert r["missing_preferred"] == ["AWS"]
    assert any(e["excerpt"] for e in r["evidence"])


def test_low_alignment_is_not_rejection():
    p = parse_resume(RESUME)
    r = score_candidate(p, {"required_skills": ["Figma", "UI/UX Design"], "min_experience_years": 2}, RESUME)
    assert r["recommendation"] == LOW
    assert "reject" not in r["recommendation_label"].lower()
    assert "recruiter" in r["explanation"].lower()


def test_matching_ignores_protected_characteristics():
    """Changing name / personal details must not change the score."""
    crit = {"required_skills": ["Python"], "min_experience_years": 2}
    a = score_candidate(parse_resume(RESUME), crit, RESUME)
    other = RESUME.replace("Jane Example", "Mohammed Example").replace("Pune", "Chennai")
    b = score_candidate(parse_resume(other), crit, other)
    assert a["overall_score"] == b["overall_score"]


def test_degree_levels():
    assert degree_level("PhD in Physics") == 4
    assert degree_level("M.Tech AI") == 3
    assert degree_level("B.E. Mechanical") == 2
    assert degree_level("Diploma in IT") == 1
