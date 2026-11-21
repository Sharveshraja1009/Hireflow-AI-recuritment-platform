from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..agents.job_analysis import job_analysis_agent
from ..database import get_db
from ..models import Application, AppStatus, Job, JobRequirement, User
from ..schemas import JobIn, JobUpdate
from ..security import get_current_user, require_recruiter
from ..serializers import application_out, job_out, page, requirement_out
from ..services.audit import audit
from ..workflow.graph import new_workflow_id

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def get_job(db, user, job_id) -> Job:
    j = db.get(Job, job_id)
    if not j or j.organization_id != user.organization_id:
        raise HTTPException(404, "Job not found")
    return j


def _counts(db, job_ids):
    rows = db.execute(select(Application.job_id, Application.status, func.count()).where(Application.job_id.in_(job_ids))
                      .group_by(Application.job_id, Application.status)).all()
    out = {jid: {"applicant_count": 0, "shortlisted_count": 0, "pending_review_count": 0} for jid in job_ids}
    for jid, st, n in rows:
        out[jid]["applicant_count"] += n
        if st in (AppStatus.SHORTLISTED, AppStatus.INTERVIEW_SCHEDULED, AppStatus.INTERVIEW_COMPLETED, AppStatus.OFFER, AppStatus.HIRED):
            out[jid]["shortlisted_count"] += n
        if st == AppStatus.AWAITING_REVIEW:
            out[jid]["pending_review_count"] += n
    return out


@router.get("")
def list_jobs(status: str | None = None, q: str | None = None, page_no: int = Query(1, alias="page", ge=1),
              page_size: int = Query(50, ge=1, le=200), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Job).where(Job.organization_id == user.organization_id)
    if status:
        stmt = stmt.where(Job.status == status)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.department.ilike(like), Job.location.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Job.status, Job.created_at.desc()).offset((page_no - 1) * page_size).limit(page_size)).all()
    counts = _counts(db, [j.id for j in rows])
    return page([job_out(j, counts[j.id]) for j in rows], total, page_no, page_size)


def _run_analysis(db, job: Job):
    job_analysis_agent({"workflow_id": new_workflow_id(), "job_id": job.id}, {"configurable": {"db": db}})


@router.post("", status_code=201)
def create_job(body: JobIn, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    j = Job(organization_id=user.organization_id, created_by_id=user.id, status="open", **body.model_dump())
    db.add(j)
    db.flush()
    audit(db, user, "job.created", "job", j.id, title=j.title)
    db.commit()
    _run_analysis(db, j)
    return job_out(j, _counts(db, [j.id])[j.id])


@router.get("/{job_id}")
def job_detail(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    j = get_job(db, user, job_id)
    req = db.scalar(select(JobRequirement).where(JobRequirement.job_id == j.id))
    apps = db.scalars(select(Application).where(Application.job_id == j.id)).all()
    items = sorted([application_out(a, with_job=False) for a in apps], key=lambda a: a["score"] or 0, reverse=True)
    return {**job_out(j, _counts(db, [j.id])[j.id]), "requirement": requirement_out(req), "applicants": items}


@router.put("/{job_id}")
def update_job(job_id: int, body: JobUpdate, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    j = get_job(db, user, job_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(j, k, v)
    audit(db, user, "job.updated", "job", j.id)
    db.commit()
    _run_analysis(db, j)
    return job_out(j, _counts(db, [j.id])[j.id])


@router.post("/{job_id}/archive")
def archive_job(job_id: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    j = get_job(db, user, job_id)
    j.status = "archived"
    audit(db, user, "job.archived", "job", j.id)
    db.commit()
    return job_out(j)


@router.post("/{job_id}/reopen")
def reopen_job(job_id: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    j = get_job(db, user, job_id)
    j.status = "open"
    audit(db, user, "job.reopened", "job", j.id)
    db.commit()
    return job_out(j)


@router.post("/{job_id}/analyze")
def analyze(job_id: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    j = get_job(db, user, job_id)
    _run_analysis(db, j)
    req = db.scalar(select(JobRequirement).where(JobRequirement.job_id == j.id))
    return requirement_out(req)
