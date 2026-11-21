"""Applications, pipeline, matching, approvals, interviews and communications."""
from collections import defaultdict
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..agents.communication import OUTBOX
from ..agents.scheduling import propose_slots
from ..database import get_db
from ..models import (Application, ApprovalRequest, AppStatus, Candidate, Communication, Interview, Job,
                      MatchingAssessment, User)
from ..schemas import CommUpdate, CompleteIn, ConfirmIn, DecisionIn, GenerateCommIn, ScheduleIn, StatusIn
from ..security import get_current_user, require_recruiter
from ..serializers import (application_out, approval_out, assessment_out, communication_out, interview_out, page)
from ..services import pipeline
from ..services.audit import audit
from ..workflow.graph import run_workflow

router = APIRouter(prefix="/api", tags=["recruitment workflow"])

STATUS_LABELS = {
    AppStatus.APPLIED: "Applied", AppStatus.PROCESSING: "Processing", AppStatus.AWAITING_REVIEW: "Awaiting Review",
    AppStatus.SHORTLISTED: "Shortlisted", AppStatus.INTERVIEW_SCHEDULED: "Interview Scheduled",
    AppStatus.INTERVIEW_COMPLETED: "Interview Completed", AppStatus.OFFER: "Offer Stage", AppStatus.HIRED: "Hired",
    AppStatus.WITHDRAWN: "Withdrawn",
}


def get_app(db, user, app_id) -> Application:
    a = db.get(Application, app_id)
    if not a or a.job.organization_id != user.organization_id:
        raise HTTPException(404, "Application not found")
    return a


def org_apps(user):
    return select(Application).join(Job).where(Job.organization_id == user.organization_id)


# ---------------- applications & pipeline ----------------
@router.get("/applications")
def list_applications(job_id: int | None = None, status: str | None = None, page_no: int = Query(1, alias="page", ge=1),
                      page_size: int = Query(50, le=200), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = org_apps(user)
    if job_id:
        stmt = stmt.where(Application.job_id == job_id)
    if status:
        stmt = stmt.where(Application.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Application.updated_at.desc()).offset((page_no - 1) * page_size).limit(page_size)).all()
    return page([application_out(a) for a in rows], total, page_no, page_size)


@router.get("/applications/{app_id}")
def application_detail(app_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = get_app(db, user, app_id)
    approvals = db.scalars(select(ApprovalRequest).where(ApprovalRequest.application_id == a.id).order_by(ApprovalRequest.id)).all()
    return {**application_out(a), "assessments": [assessment_out(m) for m in a.assessments],
            "interviews": [interview_out(i) for i in a.interviews], "approvals": [approval_out(x) for x in approvals]}


@router.patch("/applications/{app_id}/status")
def change_status(app_id: int, body: StatusIn, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    a = get_app(db, user, app_id)
    pipeline.update_status(db, user, a, body.status, body.note)
    db.refresh(a)
    return application_out(a)


@router.post("/applications/{app_id}/rematch")
def rematch(app_id: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    a = get_app(db, user, app_id)
    final = run_workflow(db, "match", candidate_id=a.candidate_id, job_id=a.job_id, resume_id=a.resume_id)
    if final.get("failed"):
        raise HTTPException(500, final["errors"][-1]["error"])
    db.refresh(a)
    return application_out(a)


@router.post("/applications/{app_id}/interviews")
def schedule(app_id: int, body: ScheduleIn, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    a = get_app(db, user, app_id)
    req = body.model_dump()
    req["earliest_date"] = body.earliest_date.isoformat() if body.earliest_date else None
    final = pipeline.request_interview(db, user, a, req)
    if final.get("failed"):
        raise HTTPException(400, final["errors"][-1]["error"])
    return interview_out(db.get(Interview, final["interview_id"]))


@router.get("/pipeline")
def pipeline_board(job_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = org_apps(user)
    if job_id:
        stmt = stmt.where(Application.job_id == job_id)
    groups = defaultdict(list)
    for a in db.scalars(stmt).all():
        groups[a.status].append(application_out(a))
    for v in groups.values():
        v.sort(key=lambda x: x["score"] or 0, reverse=True)
    return {"columns": [{"status": s, "label": STATUS_LABELS[s], "items": groups.get(s, [])} for s in AppStatus.ALL]}


# ---------------- matching ----------------
@router.get("/matching/job/{job_id}")
def ranked_for_job(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job or job.organization_id != user.organization_id:
        raise HTTPException(404, "Job not found")
    apps = db.scalars(select(Application).where(Application.job_id == job_id)).all()
    items = sorted([application_out(a, with_job=False) for a in apps], key=lambda x: x["score"] or 0, reverse=True)
    return {"job": {"id": job.id, "title": job.title}, "items": items}


@router.get("/matching/compare")
def compare(application_ids: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ids = [int(x) for x in application_ids.split(",") if x.strip().isdigit()][:5]
    if len(ids) < 2:
        raise HTTPException(400, "Select at least two applications to compare")
    return {"items": [application_out(get_app(db, user, i)) for i in ids]}


@router.get("/matching/assessments/{aid}")
def assessment_detail(aid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = db.get(MatchingAssessment, aid)
    if not m:
        raise HTTPException(404, "Assessment not found")
    get_app(db, user, m.application_id)
    return assessment_out(m)


# ---------------- approvals (human-in-the-loop) ----------------
@router.get("/approvals")
def list_approvals(status: str | None = "pending", approval_type: str | None = None, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    stmt = select(ApprovalRequest).join(Application).join(Job).where(Job.organization_id == user.organization_id)
    if status:
        stmt = stmt.where(ApprovalRequest.status == status)
    if approval_type:
        stmt = stmt.where(ApprovalRequest.approval_type == approval_type)
    rows = db.scalars(stmt.order_by(ApprovalRequest.created_at.desc()).limit(200)).all()
    return {"items": [approval_out(r, db.get(Application, r.application_id)) for r in rows], "total": len(rows)}


@router.post("/approvals/{approval_id}/decision")
def decide(approval_id: int, body: DecisionIn, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    appr = db.get(ApprovalRequest, approval_id)
    if not appr:
        raise HTTPException(404, "Approval request not found")
    app = get_app(db, user, appr.application_id)
    if appr.approval_type == "shortlist":
        pipeline.decide_shortlist(db, user, appr, body.approve, body.comment)
    elif appr.approval_type == "communication":
        pipeline.decide_communication(db, user, appr, body.approve, body.subject, body.body, body.comment)
    elif appr.approval_type == "interview":
        iv = db.get(Interview, appr.target_id)
        if body.approve:
            raise HTTPException(400, "Confirm interviews by choosing a slot (POST /api/interviews/{id}/confirm)")
        pipeline._decide(appr, user, False, body.comment)
        iv.status = "cancelled"
        db.commit()
    db.refresh(appr)
    return approval_out(appr, app)


# ---------------- interviews ----------------
@router.get("/interviews")
def list_interviews(status: str | None = None, start: datetime | None = None, end: datetime | None = None,
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Interview).join(Application).join(Job).where(Job.organization_id == user.organization_id)
    if status:
        stmt = stmt.where(Interview.status == status)
    if start:
        stmt = stmt.where(Interview.scheduled_start >= start)
    if end:
        stmt = stmt.where(Interview.scheduled_start < end)
    rows = db.scalars(stmt.order_by(Interview.scheduled_start.is_(None), Interview.scheduled_start, Interview.id.desc())).all()
    return {"items": [interview_out(i) for i in rows], "total": len(rows)}


def get_interview(db, user, iid) -> Interview:
    iv = db.get(Interview, iid)
    if not iv:
        raise HTTPException(404, "Interview not found")
    get_app(db, user, iv.application_id)
    return iv


@router.post("/interviews/{iid}/confirm")
def confirm(iid: int, body: ConfirmIn, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    iv = get_interview(db, user, iid)
    pipeline.confirm_interview(db, user, iv, body.slot_index, body.start)
    db.refresh(iv)
    return interview_out(iv)


@router.post("/interviews/{iid}/reschedule")
def reschedule(iid: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    iv = get_interview(db, user, iid)
    if iv.status not in ("proposed", "confirmed"):
        raise HTTPException(400, f"Cannot reschedule a {iv.status} interview")
    slots, _ = propose_slots(db, iv.interviewer_email, iv.application.candidate_id, iv.duration_minutes, 3,
                             start_from=iv.scheduled_start or None, exclude_id=iv.id)
    iv.proposed_slots, iv.status, iv.scheduled_start, iv.scheduled_end = slots, "proposed", None, None
    appr = db.scalar(select(ApprovalRequest).where(ApprovalRequest.approval_type == "interview", ApprovalRequest.target_id == iv.id))
    if appr:
        appr.status, appr.decided_at, appr.payload = "pending", None, {"slots": slots}
    if iv.application.status == AppStatus.INTERVIEW_SCHEDULED:
        iv.application.status = AppStatus.SHORTLISTED
    audit(db, user, "interview.rescheduled", "interview", iv.id)
    db.commit()
    return interview_out(iv)


@router.post("/interviews/{iid}/cancel")
def cancel(iid: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    iv = get_interview(db, user, iid)
    iv.status = "cancelled"
    if iv.application.status == AppStatus.INTERVIEW_SCHEDULED:
        iv.application.status = AppStatus.SHORTLISTED
    appr = db.scalar(select(ApprovalRequest).where(ApprovalRequest.approval_type == "interview", ApprovalRequest.target_id == iv.id,
                                                   ApprovalRequest.status == "pending"))
    if appr:
        pipeline._decide(appr, user, False, "Cancelled")
    audit(db, user, "interview.cancelled", "interview", iv.id)
    db.commit()
    return interview_out(iv)


@router.post("/interviews/{iid}/complete")
def complete(iid: int, body: CompleteIn, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    iv = get_interview(db, user, iid)
    if iv.status != "confirmed":
        raise HTTPException(400, "Only confirmed interviews can be completed")
    iv.status = "completed"
    iv.feedback = body.feedback
    pipeline.update_status(db, user, iv.application, AppStatus.INTERVIEW_COMPLETED)
    return interview_out(iv)


# ---------------- communications ----------------
@router.get("/communications")
def list_comms(status: str | None = None, comm_type: str | None = None, page_no: int = Query(1, alias="page", ge=1),
               page_size: int = Query(50, le=200), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Communication).join(Candidate).where(Candidate.organization_id == user.organization_id)
    if status:
        stmt = stmt.where(Communication.status == status)
    if comm_type:
        stmt = stmt.where(Communication.comm_type == comm_type)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Communication.created_at.desc(), Communication.id.desc()).offset((page_no - 1) * page_size).limit(page_size)).all()
    names = {c.id: c.full_name for c in db.scalars(select(Candidate).where(Candidate.id.in_({r.candidate_id for r in rows}))).all()}
    approvals = {a.target_id: a.id for a in db.scalars(select(ApprovalRequest).where(
        ApprovalRequest.approval_type == "communication", ApprovalRequest.status == "pending",
        ApprovalRequest.target_id.in_([r.id for r in rows]))).all()}
    return page([{**communication_out(r, names), "approval_id": approvals.get(r.id)} for r in rows], total, page_no, page_size)


@router.get("/communications/templates")
def templates(user: User = Depends(get_current_user)):
    return {"items": [
        {"type": "acknowledgement", "name": "Application acknowledgement", "description": "Confirms receipt of an application."},
        {"type": "interview_invitation", "name": "Interview invitation", "description": "Invites a candidate to a confirmed interview slot."},
        {"type": "follow_up", "name": "Follow-up", "description": "Progress update to keep candidates informed."},
        {"type": "interview_reminder", "name": "Interview reminder", "description": "Reminder ahead of a confirmed interview."},
    ]}


@router.post("/communications/generate")
def generate(body: GenerateCommIn, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    a = get_app(db, user, body.application_id)
    final = run_workflow(db, "message", application_id=a.id, comm_type=body.comm_type)
    if final.get("failed"):
        raise HTTPException(400, final["errors"][-1]["error"])
    if not final.get("communication_id"):
        raise HTTPException(409, "This message was already prepared for the application")
    c = db.get(Communication, final["communication_id"])
    return communication_out(c, {a.candidate_id: a.candidate.full_name})


def get_comm(db, user, cid) -> Communication:
    c = db.get(Communication, cid)
    if not c or db.get(Candidate, c.candidate_id).organization_id != user.organization_id:
        raise HTTPException(404, "Communication not found")
    return c


@router.patch("/communications/{cid}")
def edit_comm(cid: int, body: CommUpdate, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    c = get_comm(db, user, cid)
    if c.status not in ("draft", "pending_approval"):
        raise HTTPException(400, "Only drafts can be edited")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(c, k, v)
    audit(db, user, "communication.edited", "communication", c.id)
    db.commit()
    return communication_out(c)


@router.get("/communications/{cid}/eml")
def download_eml(cid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_comm(db, user, cid)
    path = OUTBOX / f"communication-{c.id}.eml"
    if c.status != "sent" or not path.exists():
        raise HTTPException(404, "Message has not been delivered to the outbox")
    return FileResponse(path, media_type="message/rfc822", filename=f"communication-{c.id}.eml")
