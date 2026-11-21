"""Agent 7 - Communication Agent: drafts candidate emails and delivers approved ones.

Drafts require recruiter approval. Approved messages are delivered to the local outbox
(data/outbox/*.eml). No external email service is contacted.
"""
import uuid
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from sqlalchemy import select

from ..config import BACKEND_DIR
from ..models import Application, ApprovalRequest, Candidate, Communication, Interview, Job, Organization, utcnow
from ..services.audit import notify
from .runtime import ENGINE, AgentContext, agent_node

NAME = "Communication Agent"
OUTBOX = BACKEND_DIR / "data" / "outbox"

COMM_TYPES = ["acknowledgement", "interview_invitation", "follow_up", "interview_reminder"]


def _fmt(dt: datetime | None) -> str:
    return dt.strftime("%A, %d %B %Y at %I:%M %p") if dt else "a time to be confirmed"


def compose(comm_type: str, cand: Candidate, job: Job, org: Organization, interview: Interview | None) -> tuple[str, str]:
    first = (cand.full_name or "there").split()[0]
    sign = f"Warm regards,\nTalent Acquisition Team\n{org.name}"
    if comm_type == "acknowledgement":
        return (
            f"We received your application - {job.title}",
            f"Dear {first},\n\nThank you for applying for the {job.title} position at {org.name}. "
            f"We have received your application and our recruitment team is reviewing it.\n\n"
            f"We will be in touch about next steps. Every application is reviewed by a member of our team.\n\n{sign}",
        )
    if comm_type == "interview_invitation":
        where = interview.location or ("Video call - joining link will follow" if interview.mode == "video" else "To be confirmed")
        return (
            f"Interview invitation - {job.title} at {org.name}",
            f"Dear {first},\n\nWe enjoyed reviewing your profile and would like to invite you to an interview "
            f"for the {job.title} role.\n\n"
            f"Date & time: {_fmt(interview.scheduled_start)}\nDuration: {interview.duration_minutes} minutes\n"
            f"Format: {interview.mode.title()}\nLocation: {where}\nInterviewer: {interview.interviewer_name}\n\n"
            f"Please reply to confirm your availability or suggest an alternative time.\n\n{sign}",
        )
    if comm_type == "interview_reminder":
        return (
            f"Reminder: your interview for {job.title}",
            f"Dear {first},\n\nThis is a friendly reminder of your interview for the {job.title} role on "
            f"{_fmt(interview.scheduled_start if interview else None)} with {interview.interviewer_name if interview else 'our team'}.\n\n"
            f"If you need to reschedule, simply reply to this email.\n\n{sign}",
        )
    return (
        f"Following up on your application - {job.title}",
        f"Dear {first},\n\nThank you for your continued interest in the {job.title} role at {org.name}. "
        f"We wanted to share a quick update: your application is progressing and our team will contact you shortly "
        f"with next steps.\n\n{sign}",
    )


@agent_node(NAME, "Draft candidate communication for approval")
def communication_agent(ctx: AgentContext, state: dict) -> dict:
    db = ctx.db
    comm_type = state.get("comm_type") or "acknowledgement"
    app = db.get(Application, state["application_id"])
    cand, job = db.get(Candidate, app.candidate_id), db.get(Job, app.job_id)
    org = db.get(Organization, job.organization_id)

    if comm_type == "acknowledgement":
        existing = db.scalar(select(Communication).where(Communication.application_id == app.id,
                                                         Communication.comm_type == "acknowledgement"))
        if existing:
            return {"_status": "skipped", "_summary": "Acknowledgement already prepared for this application"}

    interview = None
    if state.get("interview_id"):
        interview = db.get(Interview, state["interview_id"])
    elif comm_type in ("interview_invitation", "interview_reminder"):
        interview = db.scalar(select(Interview).where(Interview.application_id == app.id, Interview.status == "confirmed")
                              .order_by(Interview.id.desc()))
        if interview is None:
            raise ValueError("No confirmed interview exists for this application")

    ctx.task(f"Composing {comm_type.replace('_', ' ')}")
    subject, body = compose(comm_type, cand, job, org, interview)
    ctx.tool("template_engine.render", f"Rendered '{comm_type}' template", recipient=cand.email)
    comm = Communication(application_id=app.id, candidate_id=cand.id, comm_type=comm_type, recipient=cand.email,
                         subject=subject, body=body, status="pending_approval", engine=ENGINE)
    db.add(comm)
    db.flush()
    db.add(ApprovalRequest(application_id=app.id, approval_type="communication", target_id=comm.id,
                           requested_by_agent=NAME, summary=f"Approve {comm_type.replace('_', ' ')} to {cand.full_name}",
                           payload={"subject": subject}))
    notify(db, org.id, "Email awaiting approval", f"{subject} -> {cand.full_name}", link="/communications")
    ctx.tool("recruiter_notifier.push", "Recruiter notified of pending draft")
    return {"communication_id": comm.id, "_summary": f"Drafted '{subject}' - awaiting recruiter approval"}


def write_eml(comm: Communication, org_name: str) -> str:
    OUTBOX.mkdir(parents=True, exist_ok=True)
    msg_id = f"<{uuid.uuid4().hex}@hireflow.local>"
    msg = EmailMessage()
    msg["From"] = f"{org_name} Talent Team <talent@hireflow.local>"
    msg["To"] = comm.recipient or "undisclosed-recipient"
    msg["Subject"] = comm.subject
    msg["Message-ID"] = msg_id
    msg["Date"] = utcnow().strftime("%a, %d %b %Y %H:%M:%S +0000")
    msg.set_content(comm.body)
    Path(OUTBOX / f"communication-{comm.id}.eml").write_bytes(bytes(msg))
    return msg_id


@agent_node(NAME, "Deliver approved communication")
def dispatch_agent(ctx: AgentContext, state: dict) -> dict:
    db = ctx.db
    comm = db.get(Communication, state["communication_id"])
    approval = db.scalar(select(ApprovalRequest).where(ApprovalRequest.approval_type == "communication",
                                                       ApprovalRequest.target_id == comm.id))
    if not approval or approval.status != "approved":
        raise PermissionError("Communication has not been approved by a recruiter")
    if comm.status == "sent":
        return {"_status": "skipped", "_summary": "Already delivered"}
    if not comm.recipient:
        comm.status = "failed"
        comm.error = "Candidate has no email address on file"
        return {"_status": "failed", "_summary": comm.error}
    org_name = "HireFlow"
    if comm.application_id:
        app = db.get(Application, comm.application_id)
        org_name = db.get(Organization, db.get(Job, app.job_id).organization_id).name
    ctx.task("Writing message to local outbox")
    comm.provider_message_id = write_eml(comm, org_name)
    comm.provider = "local_outbox"
    comm.status = "sent"
    comm.sent_at = utcnow()
    ctx.tool("outbox.deliver", f"Stored as communication-{comm.id}.eml", recipient=comm.recipient)
    return {"_summary": f"Delivered '{comm.subject}' to local outbox for {comm.recipient}"}
