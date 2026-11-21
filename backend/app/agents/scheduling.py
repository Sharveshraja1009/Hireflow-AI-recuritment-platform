"""Agent 6 - Interview Scheduling Agent: conflict-free slot proposals on the HireFlow calendar."""
from datetime import datetime, timedelta

from sqlalchemy import select

from ..models import Application, ApprovalRequest, Candidate, Interview, utcnow
from .runtime import AgentContext, agent_node

NAME = "Interview Scheduling Agent"
DAY_SLOTS = [(10, 0), (11, 30), (14, 0), (15, 30), (17, 0)]
WORK_END_HOUR = 18


def busy_intervals(db, interviewer_email: str | None, candidate_id: int, exclude_id: int | None = None):
    rows = db.scalars(select(Interview).where(Interview.status.in_(["proposed", "confirmed"]))).all()
    out = []
    for iv in rows:
        if iv.id == exclude_id:
            continue
        same_interviewer = interviewer_email and iv.interviewer_email and iv.interviewer_email.lower() == interviewer_email.lower()
        same_candidate = iv.application and iv.application.candidate_id == candidate_id
        if not (same_interviewer or same_candidate):
            continue
        if iv.status == "confirmed" and iv.scheduled_start:
            out.append((iv.scheduled_start, iv.scheduled_end or iv.scheduled_start + timedelta(minutes=iv.duration_minutes)))
        elif iv.status == "proposed":  # tentatively hold proposed slots too
            for s in iv.proposed_slots or []:
                st = datetime.fromisoformat(s["start"])
                out.append((st, datetime.fromisoformat(s["end"])))
    return out


def overlaps(start, end, intervals) -> bool:
    return any(start < e and s < end for s, e in intervals)


def propose_slots(db, interviewer_email, candidate_id, duration: int, count: int = 3, start_from: datetime | None = None,
                  exclude_id: int | None = None):
    busy = busy_intervals(db, interviewer_email, candidate_id, exclude_id)
    day = (start_from or utcnow()).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    slots, used_days, checked = [], set(), 0
    while len(slots) < count and checked < 30:
        if day.weekday() < 5:
            for h, m in DAY_SLOTS:
                start = day.replace(hour=h, minute=m)
                end = start + timedelta(minutes=duration)
                if end.hour > WORK_END_HOUR or (end.hour == WORK_END_HOUR and end.minute > 0):
                    continue
                if overlaps(start, end, busy) or day.date() in used_days:
                    continue
                slots.append({"start": start.isoformat(timespec="minutes"), "end": end.isoformat(timespec="minutes")})
                used_days.add(day.date())  # spread proposals across days
                break
        day += timedelta(days=1)
        checked += 1
    return slots, len(busy)


@agent_node(NAME, "Propose conflict-free interview slots")
def scheduling_agent(ctx: AgentContext, state: dict) -> dict:
    db = ctx.db
    req = state["schedule_request"]
    app = db.get(Application, state["application_id"])
    cand = db.get(Candidate, app.candidate_id)
    duration = int(req.get("duration_minutes") or 45)

    ctx.task("Checking interviewer and candidate availability")
    start_from = datetime.fromisoformat(req["earliest_date"]) if req.get("earliest_date") else None
    slots, n_busy = propose_slots(db, req.get("interviewer_email"), cand.id, duration, 3, start_from)
    ctx.tool("hireflow_calendar.availability", f"{n_busy} existing commitments checked; {len(slots)} free slots found",
             interviewer=req.get("interviewer_email"), duration=duration)
    if not slots:
        raise ValueError("No conflict-free slots found in the next 30 days")

    iv = Interview(
        application_id=app.id,
        status="proposed",
        proposed_slots=slots,
        duration_minutes=duration,
        interviewer_name=req.get("interviewer_name") or "Hiring Panel",
        interviewer_email=req.get("interviewer_email"),
        mode=req.get("mode") or "video",
        location=req.get("location"),
        notes=req.get("notes"),
    )
    db.add(iv)
    db.flush()
    db.add(ApprovalRequest(application_id=app.id, approval_type="interview", target_id=iv.id, requested_by_agent=NAME,
                           summary=f"Confirm interview slot for {cand.full_name}", payload={"slots": slots}))
    ctx.tool("approval_queue.open", "Interview proposal awaiting recruiter confirmation")
    app.workflow_stage = "interview_proposed"
    return {"interview_id": iv.id, "_summary": f"Proposed {len(slots)} slots for {cand.full_name} ({duration} min) - awaiting recruiter confirmation"}
