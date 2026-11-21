"""Recruiter (human) actions on the pipeline. Consequential steps always pass through here."""
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select

from ..models import Application, ApprovalRequest, AppStatus, Communication, Interview, utcnow
from .audit import audit


def _decide(approval: ApprovalRequest, user, approve: bool, comment: str | None):
    if approval.status != "pending":
        raise HTTPException(409, f"Approval already {approval.status}")
    approval.status = "approved" if approve else "declined"
    approval.decided_by_id = getattr(user, "id", None)
    approval.decided_at = utcnow()
    approval.comment = comment


def decide_shortlist(db, user, approval: ApprovalRequest, approve: bool, comment: str | None = None) -> Application:
    app = db.get(Application, approval.application_id)
    _decide(approval, user, approve, comment)
    if approve:
        app.status = AppStatus.SHORTLISTED
        app.workflow_stage = "shortlisted"
    else:
        note = f"Shortlist not approved by {getattr(user, 'full_name', 'recruiter')}" + (f": {comment}" if comment else "")
        app.recruiter_notes = ((app.recruiter_notes or "") + "\n" + note).strip()
        app.workflow_stage = "reviewed"
    audit(db, user, "shortlist.approved" if approve else "shortlist.declined", "application", app.id, comment=comment)
    db.commit()
    return app


def request_interview(db, user, app: Application, request: dict) -> dict:
    from ..workflow.graph import run_workflow

    if app.status not in (AppStatus.SHORTLISTED, AppStatus.INTERVIEW_SCHEDULED, AppStatus.INTERVIEW_COMPLETED):
        raise HTTPException(400, "Candidate must be shortlisted (recruiter approval) before scheduling an interview")
    audit(db, user, "interview.requested", "application", app.id)
    db.commit()
    return run_workflow(db, "schedule", application_id=app.id, schedule_request=request)


def confirm_interview(db, user, interview: Interview, slot_index: int | None = None, custom_start: datetime | None = None) -> Interview:
    from ..agents.scheduling import busy_intervals, overlaps
    from ..workflow.graph import run_workflow

    if interview.status != "proposed":
        raise HTTPException(409, f"Interview is already {interview.status}")
    if custom_start:
        start = custom_start
    else:
        slots = interview.proposed_slots or []
        if slot_index is None or not (0 <= slot_index < len(slots)):
            raise HTTPException(400, "Choose one of the proposed slots")
        start = datetime.fromisoformat(slots[slot_index]["start"])
    end = start + timedelta(minutes=interview.duration_minutes)
    app = db.get(Application, interview.application_id)
    busy = [b for b in busy_intervals(db, interview.interviewer_email, app.candidate_id, exclude_id=interview.id)]
    if overlaps(start, end, busy):
        raise HTTPException(409, "That slot now conflicts with another interview")
    interview.scheduled_start, interview.scheduled_end = start, end
    interview.status = "confirmed"
    interview.approved_by_id = getattr(user, "id", None)
    approval = db.scalar(select(ApprovalRequest).where(ApprovalRequest.approval_type == "interview",
                                                       ApprovalRequest.target_id == interview.id))
    if approval and approval.status == "pending":
        _decide(approval, user, True, None)
    app.status = AppStatus.INTERVIEW_SCHEDULED
    app.workflow_stage = "interview_confirmed"
    audit(db, user, "interview.confirmed", "interview", interview.id, start=start.isoformat())
    db.commit()
    run_workflow(db, "invite", application_id=app.id, interview_id=interview.id, comm_type="interview_invitation")
    return interview


def decide_communication(db, user, approval: ApprovalRequest, approve: bool, subject: str | None = None,
                         body: str | None = None, comment: str | None = None) -> Communication:
    from ..workflow.graph import run_workflow

    comm = db.get(Communication, approval.target_id)
    if subject:
        comm.subject = subject
    if body:
        comm.body = body
    _decide(approval, user, approve, comment)
    if not approve:
        comm.status = "discarded"
    audit(db, user, "communication.approved" if approve else "communication.discarded", "communication", comm.id)
    db.commit()
    if approve:
        run_workflow(db, "dispatch", communication_id=comm.id, application_id=comm.application_id)
        db.refresh(comm)
    return comm


ALLOWED_MANUAL = set(AppStatus.ALL)


def update_status(db, user, app: Application, status: str, note: str | None = None) -> Application:
    if status not in ALLOWED_MANUAL:
        raise HTTPException(400, f"Unknown status '{status}'")
    if status == AppStatus.SHORTLISTED and app.status == AppStatus.AWAITING_REVIEW:
        pending = db.scalar(select(ApprovalRequest).where(ApprovalRequest.application_id == app.id,
                                                          ApprovalRequest.approval_type == "shortlist",
                                                          ApprovalRequest.status == "pending"))
        if pending:
            return decide_shortlist(db, user, pending, True, note)
    old = app.status
    app.status = status
    app.workflow_stage = status
    if status == AppStatus.INTERVIEW_COMPLETED:
        for iv in app.interviews:
            if iv.status == "confirmed":
                iv.status = "completed"
    if note:
        app.recruiter_notes = ((app.recruiter_notes or "") + "\n" + note).strip()
    audit(db, user, "application.status_changed", "application", app.id, old=old, new=status)
    db.commit()
    return app
