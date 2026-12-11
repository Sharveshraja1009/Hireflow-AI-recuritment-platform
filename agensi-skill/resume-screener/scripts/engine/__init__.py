"""Offline resume-screening engine.

Deterministic, explainable candidate scoring with zero external API calls.
Modules:
    skills          - skill taxonomy + normalization
    resume_parser   - raw resume text -> structured profile (never invents data)
    job_analyzer    - job description -> structured required/preferred criteria
    matcher         - profile + criteria -> explainable weighted score
"""
from .job_analyzer import analyze_job
from .matcher import score_candidate
from .resume_parser import parse_resume
from .skills import find_skills, normalize_skill

__all__ = ["analyze_job", "score_candidate", "parse_resume", "find_skills", "normalize_skill"]
