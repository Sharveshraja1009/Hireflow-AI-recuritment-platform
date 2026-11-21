"""Agent 4 - Candidate Matching Agent: explainable weighted assessment."""
from sqlalchemy import select

from ..models import Application, AppStatus, CandidateProfile, MatchingAssessment, Resume
from ..services.matcher import score_candidate
from .runtime import ENGINE, AgentContext, agent_node

NAME = "Candidate Matching Agent"


def profile_dict(p: CandidateProfile) -> dict:
    return {
        "skills": p.skills or [],
        "education": p.education or [],
        "experience": p.experience or [],
        "total_experience_years": p.total_experience_years or 0,
        "missing_fields": p.missing_fields or [],
        "experience_source": "employment dates" if p.experience else "not determinable",
    }


@agent_node(NAME, "Compare candidate profile against job criteria")
def matching_agent(ctx: AgentContext, state: dict) -> dict:
    db = ctx.db
    cand_id, job_id = state["candidate_id"], state["job_id"]
    app = db.scalar(select(Application).where(Application.candidate_id == cand_id, Application.job_id == job_id))
    if app is None:
        app = Application(candidate_id=cand_id, job_id=job_id, resume_id=state.get("resume_id"), status=AppStatus.APPLIED)
        db.add(app)
        db.flush()
        ctx.tool("application_store.create", f"Created application #{app.id}")
    if app.status in (AppStatus.APPLIED, AppStatus.PROCESSING, AppStatus.AWAITING_REVIEW):
        app.status = AppStatus.PROCESSING
    app.workflow_id = ctx.workflow_id
    app.workflow_stage = "matching"
    if state.get("resume_id"):
        app.resume_id = state["resume_id"]
    ctx.execution.application_id = app.id

    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.candidate_id == cand_id))
    if profile is None:
        raise ValueError("Candidate has no extracted profile")
    resume = db.get(Resume, profile.resume_id) if profile.resume_id else None
    ctx.task("Scoring skills, experience and education")
    result = score_candidate(profile_dict(profile), state["criteria"], (resume.raw_text if resume else "") or "")
    ctx.tool(
        "matcher.score",
        f"Score {result['overall_score']} (required {result['required_coverage']:.0%}, experience {result['experience_alignment']:.0%})",
        weights=result["scoring_weights"],
    )
    a = MatchingAssessment(
        application_id=app.id,
        engine=ENGINE,
        recommendation_reason=result["recommendation_label"],
        **{k: v for k, v in result.items() if k not in ("recommendation_label",)},
    )
    db.add(a)
    db.flush()
    return {
        "application_id": app.id,
        "assessment_id": a.id,
        "_summary": f"Match score {a.overall_score}/100 - {result['recommendation_label']}",
    }
