"""Agent 3 - Job Analysis Agent: turns a job description into structured criteria."""
import hashlib
import json

from ..models import Job, JobRequirement
from ..services.job_analyzer import analyze_job
from .runtime import ENGINE, AgentContext, agent_node

NAME = "Job Analysis Agent"


def job_source_hash(job: Job) -> str:
    raw = json.dumps(
        [job.title, job.description, job.required_skills, job.preferred_skills, job.min_experience_years, job.education_requirement],
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def analyze_and_store(db, job: Job) -> tuple[JobRequirement, bool]:
    """Return (requirement, reused_cache)."""
    from sqlalchemy import select

    h = job_source_hash(job)
    req = db.scalar(select(JobRequirement).where(JobRequirement.job_id == job.id))
    if req and req.source_hash == h:
        return req, True
    a = analyze_job(job.description, job.required_skills, job.preferred_skills, job.min_experience_years,
                    job.education_requirement, job.title)
    req = req or JobRequirement(job_id=job.id)
    req.required_skills = a["required_skills"]
    req.preferred_skills = a["preferred_skills"]
    req.min_experience_years = a["min_experience_years"]
    req.education = a["education"]
    req.responsibilities = a["responsibilities"]
    req.summary = a["summary"]
    req.engine = ENGINE
    req.source_hash = h
    db.add(req)
    db.flush()
    return req, False


def criteria_dict(req: JobRequirement) -> dict:
    from ..services.resume_parser import degree_level

    return {
        "required_skills": req.required_skills,
        "preferred_skills": req.preferred_skills,
        "min_experience_years": req.min_experience_years,
        "education": req.education,
        "education_level": degree_level(req.education or ""),
    }


@agent_node(NAME, "Analyse job description into structured criteria")
def job_analysis_agent(ctx: AgentContext, state: dict) -> dict:
    job = ctx.db.get(Job, state["job_id"])
    if job is None:
        raise ValueError(f"Job {state['job_id']} not found")
    ctx.task(f"Analysing '{job.title}'")
    req, cached = analyze_and_store(ctx.db, job)
    ctx.tool(
        "job_analyzer.analyze" if not cached else "criteria_cache.lookup",
        "Reused up-to-date criteria" if cached else "Extracted criteria from description and recruiter inputs",
        required=len(req.required_skills),
        preferred=len(req.preferred_skills),
    )
    return {
        "criteria": criteria_dict(req),
        "_summary": f"'{job.title}': {len(req.required_skills)} required, {len(req.preferred_skills)} preferred skills, "
        f"min {req.min_experience_years:g} yrs",
    }
