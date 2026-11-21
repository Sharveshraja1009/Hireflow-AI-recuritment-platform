from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Application, Candidate, CandidateProfile, Communication, Interview, Job, MatchingAssessment, User
from ..schemas import ApplyIn, CandidateUpdate
from ..security import get_current_user, require_admin, require_recruiter
from ..serializers import (application_out, assessment_out, candidate_brief, communication_out, interview_out, iso, page,
                           resume_out)
from ..services.audit import audit
from ..workflow.graph import run_workflow

router = APIRouter(prefix="/api/candidates", tags=["candidates"])


def get_candidate(db, user, cid) -> Candidate:
    c = db.get(Candidate, cid)
    if not c or c.organization_id != user.organization_id:
        raise HTTPException(404, "Candidate not found")
    return c


@router.get("")
def list_candidates(q: str | None = None, skill: str | None = None, job_id: int | None = None, status: str | None = None,
                    min_experience: float | None = None, page_no: int = Query(1, alias="page", ge=1),
                    page_size: int = Query(25, ge=1, le=200), user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    stmt = select(Candidate).outerjoin(CandidateProfile).where(Candidate.organization_id == user.organization_id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Candidate.full_name.ilike(like), Candidate.email.ilike(like), Candidate.location.ilike(like),
                              CandidateProfile.headline.ilike(like)))
    if skill:
        stmt = stmt.where(cast(CandidateProfile.skills, String).ilike(f"%{skill}%"))
    if min_experience is not None:
        stmt = stmt.where(CandidateProfile.total_experience_years >= min_experience)
    if job_id or status:
        sub = select(Application.candidate_id)
        if job_id:
            sub = sub.where(Application.job_id == job_id)
        if status:
            sub = sub.where(Application.status == status)
        stmt = stmt.where(Candidate.id.in_(sub))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Candidate.created_at.desc()).offset((page_no - 1) * page_size).limit(page_size)).all()
    items = []
    for c in rows:
        apps = c.applications
        best = max((a.assessments[-1].overall_score for a in apps if a.assessments), default=None)
        items.append({**candidate_brief(c), "application_count": len(apps), "best_score": best,
                      "statuses": sorted({a.status for a in apps}),
                      "jobs": [{"id": a.job.id, "title": a.job.title, "status": a.status} for a in apps]})
    return page(items, total, page_no, page_size)


@router.get("/{cid}")
def candidate_detail(cid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_candidate(db, user, cid)
    p = c.profile
    app_ids = [a.id for a in c.applications]
    history = db.scalars(select(MatchingAssessment).where(MatchingAssessment.application_id.in_(app_ids))
                         .order_by(MatchingAssessment.created_at.desc())).all() if app_ids else []
    job_titles = {a.id: a.job.title for a in c.applications}
    comms = db.scalars(select(Communication).where(Communication.candidate_id == c.id).order_by(Communication.created_at.desc())).all()
    ivs = db.scalars(select(Interview).where(Interview.application_id.in_(app_ids)).order_by(Interview.created_at.desc())).all() if app_ids else []
    return {
        **candidate_brief(c),
        "linkedin": c.linkedin,
        "profile": None if not p else {
            "headline": p.headline, "summary": p.summary, "skills": p.skills, "education": p.education,
            "experience": p.experience, "projects": p.projects, "certifications": p.certifications,
            "achievements": p.achievements, "total_experience_years": p.total_experience_years,
            "missing_fields": p.missing_fields, "engine": p.engine, "updated_at": iso(p.updated_at)},
        "resumes": [resume_out(r) for r in c.resumes],
        "applications": [application_out(a, with_candidate=False) for a in c.applications],
        "assessment_history": [{**assessment_out(m), "job_title": job_titles.get(m.application_id)} for m in history],
        "communications": [communication_out(m, {c.id: c.full_name}) for m in comms],
        "interviews": [interview_out(i) for i in ivs],
    }


@router.patch("/{cid}")
def update_candidate(cid: int, body: CandidateUpdate, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    c = get_candidate(db, user, cid)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(c, k, v)
    audit(db, user, "candidate.updated", "candidate", c.id)
    db.commit()
    return candidate_brief(c)


@router.delete("/{cid}")
def delete_candidate(cid: int, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    from ..services import documents

    from ..agents.communication import OUTBOX
    from ..models import AgentEvent, AgentExecution, ApprovalRequest, AuditLog, Notification

    c = get_candidate(db, user, cid)
    resume_ids = [r.id for r in c.resumes]
    app_ids = [a.id for a in c.applications]
    workflows = {r.workflow_id for r in c.resumes if r.workflow_id} | {a.workflow_id for a in c.applications if a.workflow_id}
    if resume_ids or app_ids:
        workflows |= set(db.scalars(select(AgentExecution.workflow_id).where(
            or_(AgentExecution.resume_id.in_(resume_ids or [0]), AgentExecution.application_id.in_(app_ids or [0])))).all())
    # files: resumes + delivered emails
    for r in c.resumes:
        try:
            documents.file_path(r.stored_filename).unlink(missing_ok=True)
        except documents.DocumentError:
            pass
    for m in db.scalars(select(Communication).where(Communication.candidate_id == c.id)).all():
        (OUTBOX / f"communication-{m.id}.eml").unlink(missing_ok=True)
    # agent logs mention the candidate by name - remove the whole workflow history
    if workflows:
        db.execute(AgentEvent.__table__.delete().where(AgentEvent.workflow_id.in_(workflows)))
        db.execute(AgentExecution.__table__.delete().where(AgentExecution.workflow_id.in_(workflows)))
    if app_ids:
        db.execute(ApprovalRequest.__table__.delete().where(ApprovalRequest.application_id.in_(app_ids)))
    db.execute(Notification.__table__.delete().where(Notification.link == f"/candidates/{c.id}"))
    for a in db.scalars(select(AuditLog).where(or_(
            (AuditLog.entity_type == "candidate") & (AuditLog.entity_id == c.id),
            (AuditLog.entity_type == "resume") & (AuditLog.entity_id.in_(resume_ids or [0]))))).all():
        a.details = {}  # keep the trail of actions, drop personal details such as file names
    audit(db, user, "candidate.deleted", "candidate", c.id)
    db.delete(c)
    db.commit()
    return {"ok": True}


@router.post("/{cid}/apply")
def apply_to_job(cid: int, body: ApplyIn, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """Run job analysis -> matching -> decision support for an existing candidate against a job."""
    c = get_candidate(db, user, cid)
    job = db.get(Job, body.job_id)
    if not job or job.organization_id != user.organization_id:
        raise HTTPException(404, "Job not found")
    if job.status != "open":
        raise HTTPException(400, "Job is archived")
    if not c.profile:
        raise HTTPException(400, "Candidate has no extracted profile yet")
    audit(db, user, "candidate.matched", "candidate", c.id, job_id=job.id)
    db.commit()
    final = run_workflow(db, "match", candidate_id=c.id, job_id=job.id, resume_id=c.profile.resume_id)
    if final.get("failed"):
        raise HTTPException(500, f"Workflow failed: {final['errors'][-1]['error']}")
    app = db.get(Application, final["application_id"])
    db.refresh(app)
    return application_out(app)
