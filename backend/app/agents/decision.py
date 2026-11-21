"""Agent 5 - Recruitment Decision Support Agent.

Produces recruiter-facing recommendations and opens a human approval request.
It NEVER rejects a candidate: every candidate goes to recruiter review.
"""
from sqlalchemy import select

from ..models import Application, ApprovalRequest, AppStatus, Candidate, Job, MatchingAssessment
from ..services.audit import notify
from ..services.matcher import RECOMMENDATION_LABELS
from .runtime import AgentContext, agent_node

NAME = "Recruitment Decision Support Agent"


def build_summary(name: str, a: MatchingAssessment) -> str:
    label = RECOMMENDATION_LABELS.get(a.recommendation, a.recommendation)
    strengths = ", ".join(a.matched_required[:4]) or "no required skills evidenced"
    gaps = ", ".join(a.missing_required[:4]) or "none in required skills"
    text = f"{name} - {label} (score {a.overall_score:g}/100). Strengths: {strengths}. Gaps: {gaps}."
    if a.uncertainties:
        text += f" {len(a.uncertainties)} point(s) need verification by the recruiter."
    return text


@agent_node(NAME, "Prepare shortlist recommendation for recruiter review")
def decision_agent(ctx: AgentContext, state: dict) -> dict:
    db = ctx.db
    app = db.get(Application, state["application_id"])
    a = db.get(MatchingAssessment, state["assessment_id"])
    cand = db.get(Candidate, app.candidate_id)
    job = db.get(Job, app.job_id)

    ctx.task("Categorising candidate for human review")
    summary = build_summary(cand.full_name, a)
    app.recommendation = a.recommendation
    app.recommendation_summary = summary
    app.workflow_stage = "awaiting_review"
    if app.status in (AppStatus.APPLIED, AppStatus.PROCESSING):
        app.status = AppStatus.AWAITING_REVIEW

    pending = db.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.application_id == app.id,
            ApprovalRequest.approval_type == "shortlist",
            ApprovalRequest.status == "pending",
        )
    )
    if app.status == AppStatus.AWAITING_REVIEW:
        if pending is None:
            pending = ApprovalRequest(application_id=app.id, approval_type="shortlist", requested_by_agent=NAME)
            db.add(pending)
        pending.target_id = a.id
        pending.summary = summary
        pending.payload = {"score": a.overall_score, "recommendation": a.recommendation}
        ctx.tool("approval_queue.open", "Shortlist decision queued for recruiter")
        notify(db, job.organization_id, "Candidate ready for review",
               f"{cand.full_name} for {job.title}: score {a.overall_score:g}", link=f"/candidates/{cand.id}")
    return {"_summary": summary}
