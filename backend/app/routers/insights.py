"""Dashboard, analytics, agent monitor, notifications and settings."""
import asyncio
from collections import Counter, defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, get_db
from ..models import (AgentEvent, AgentExecution, Application, ApprovalRequest, AppStatus, Candidate, Communication,
                      Interview, Job, Notification, Organization, User, utcnow)
from ..schemas import OrgUpdate
from ..security import decode_token, get_current_user, require_admin
from ..serializers import event_out, execution_out, iso, page
from ..services.audit import audit
from ..workflow.graph import GRAPH

router = APIRouter(prefix="/api", tags=["insights"])

AGENTS = [
    ("Resume Intake Agent", "Validates file type, size and signature; detects duplicates; registers documents."),
    ("Resume Intelligence Agent", "Extracts text (PyMuPDF / python-docx) and parses a structured candidate profile."),
    ("Job Analysis Agent", "Turns job descriptions into structured required/preferred criteria."),
    ("Candidate Matching Agent", "Computes an explainable weighted match score with evidence and uncertainty."),
    ("Recruitment Decision Support Agent", "Categorises candidates for recruiter review and opens approval requests."),
    ("Interview Scheduling Agent", "Proposes conflict-free interview slots on the HireFlow calendar."),
    ("Communication Agent", "Drafts candidate emails, notifies recruiters and delivers approved messages to the outbox."),
]
SHORTLIST_PLUS = {AppStatus.SHORTLISTED, AppStatus.INTERVIEW_SCHEDULED, AppStatus.INTERVIEW_COMPLETED, AppStatus.OFFER, AppStatus.HIRED}
FUNNEL = [("Applied", None), ("Reviewed", {AppStatus.AWAITING_REVIEW} | SHORTLIST_PLUS), ("Shortlisted", SHORTLIST_PLUS),
          ("Interviewed", {AppStatus.INTERVIEW_SCHEDULED, AppStatus.INTERVIEW_COMPLETED, AppStatus.OFFER, AppStatus.HIRED}),
          ("Offer", {AppStatus.OFFER, AppStatus.HIRED}), ("Hired", {AppStatus.HIRED})]


def _apps(db, user):
    return db.scalars(select(Application).join(Job).where(Job.organization_id == user.organization_id)).all()


def _funnel(apps):
    out = []
    for label, statuses in FUNNEL:
        out.append({"stage": label, "count": len(apps) if statuses is None else sum(a.status in statuses for a in apps)})
    return out


def _org_exec_filter(stmt, user):
    # executions belong to the org through their application or resume; orchestrator-level filter is by workflow ids
    return stmt


@router.get("/dashboard")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    org = user.organization_id
    apps = _apps(db, user)
    pending = db.scalar(select(func.count()).select_from(ApprovalRequest).join(Application).join(Job)
                        .where(Job.organization_id == org, ApprovalRequest.status == "pending"))
    interviews = db.scalar(select(func.count()).select_from(Interview).join(Application).join(Job)
                           .where(Job.organization_id == org, Interview.status == "confirmed"))
    since = utcnow() - timedelta(days=7)
    execs = db.scalars(select(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(500)).all()
    by_agent = defaultdict(lambda: {"runs": 0, "success": 0, "failed": 0})
    for e in execs:
        by_agent[e.agent_name]["runs"] += 1
        if e.status in ("success", "skipped"):
            by_agent[e.agent_name]["success"] += 1
        elif e.status == "failed":
            by_agent[e.agent_name]["failed"] += 1
    recent = db.scalars(select(AgentEvent).where(AgentEvent.event_type.in_(["completed", "failed"]))
                        .order_by(AgentEvent.id.desc()).limit(12)).all()
    top = sorted([a for a in apps if a.assessments and a.status == AppStatus.AWAITING_REVIEW],
                 key=lambda a: a.assessments[-1].overall_score, reverse=True)[:5]
    upcoming = db.scalars(select(Interview).join(Application).join(Job).where(
        Job.organization_id == org, Interview.status == "confirmed", Interview.scheduled_start >= utcnow())
        .order_by(Interview.scheduled_start).limit(5)).all()
    return {
        "stats": {
            "total_candidates": db.scalar(select(func.count()).select_from(Candidate).where(Candidate.organization_id == org)),
            "total_applications": len(apps),
            "active_jobs": db.scalar(select(func.count()).select_from(Job).where(Job.organization_id == org, Job.status == "open")),
            "shortlisted": sum(a.status in SHORTLIST_PLUS for a in apps),
            "pending_reviews": pending,
            "interviews_scheduled": interviews,
            "applications_this_week": sum(a.created_at >= since for a in apps),
            "hired": sum(a.status == AppStatus.HIRED for a in apps),
        },
        "funnel": _funnel(apps),
        "status_breakdown": [{"status": s, "count": sum(a.status == s for a in apps)} for s in AppStatus.ALL],
        "agent_summary": [{"agent": n, **by_agent[n]} for n, _ in AGENTS],
        "recent_activity": [event_out(e) for e in recent],
        "top_pending": [{"application_id": a.id, "candidate_id": a.candidate_id, "candidate": a.candidate.full_name,
                         "job": a.job.title, "score": a.assessments[-1].overall_score, "recommendation": a.recommendation}
                        for a in top],
        "upcoming_interviews": [{"id": i.id, "candidate": i.application.candidate.full_name, "job": i.application.job.title,
                                 "start": iso(i.scheduled_start), "interviewer": i.interviewer_name, "mode": i.mode}
                                for i in upcoming],
    }


@router.get("/analytics")
def analytics(weeks: int = Query(8, ge=1, le=52), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    apps = _apps(db, user)
    now = utcnow()
    start = (now - timedelta(weeks=weeks)).replace(hour=0, minute=0, second=0, microsecond=0)
    buckets = []
    for w in range(weeks):
        ws = start + timedelta(weeks=w)
        we = ws + timedelta(weeks=1)
        in_week = [a for a in apps if ws <= a.created_at < we]
        buckets.append({"week": ws.strftime("%d %b"), "applications": len(in_week),
                        "shortlisted": sum(a.status in SHORTLIST_PLUS for a in in_week)})
    jobs = db.scalars(select(Job).where(Job.organization_id == user.organization_id)).all()
    per_job = []
    for j in jobs:
        ja = [a for a in apps if a.job_id == j.id]
        scores = [a.assessments[-1].overall_score for a in ja if a.assessments]
        per_job.append({"job": j.title, "status": j.status, "applicants": len(ja), "shortlisted": sum(a.status in SHORTLIST_PLUS for a in ja),
                        "avg_score": round(sum(scores) / len(scores), 1) if scores else None})
    recs = Counter(a.recommendation for a in apps if a.recommendation)
    ivs = db.scalars(select(Interview).join(Application).join(Job).where(Job.organization_id == user.organization_id)).all()
    iv_status = Counter(i.status for i in ivs)
    score_bins = Counter()
    for a in apps:
        if a.assessments:
            s = a.assessments[-1].overall_score
            score_bins[min(int(s // 20), 4)] += 1
    hired = sum(a.status == AppStatus.HIRED for a in apps)
    shortlisted = sum(a.status in SHORTLIST_PLUS for a in apps)
    comms = db.scalars(select(Communication).join(Candidate).where(Candidate.organization_id == user.organization_id)).all()
    return {
        "applications_over_time": buckets,
        "funnel": _funnel(apps),
        "by_job": per_job,
        "recommendations": [{"recommendation": k, "count": v} for k, v in recs.items()],
        "score_distribution": [{"range": f"{i * 20}-{i * 20 + 20}", "count": score_bins.get(i, 0)} for i in range(5)],
        "interviews": [{"status": k, "count": iv_status.get(k, 0)} for k in ("proposed", "confirmed", "completed", "cancelled")],
        "communications": {"sent": sum(c.status == "sent" for c in comms), "pending": sum(c.status == "pending_approval" for c in comms)},
        "conversion": {
            "applications": len(apps), "shortlisted": shortlisted, "hired": hired,
            "shortlist_rate": round(shortlisted / len(apps), 3) if apps else 0,
            "hire_rate": round(hired / len(apps), 3) if apps else 0,
            "interview_to_hire": round(hired / max(1, iv_status.get("completed", 0)), 3),
        },
    }


# ---------------- agent monitor ----------------
@router.get("/agents")
def agent_catalog(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    out = []
    for name, desc in AGENTS:
        rows = db.execute(select(AgentExecution.status, func.count(), func.avg(AgentExecution.duration_ms))
                          .where(AgentExecution.agent_name == name).group_by(AgentExecution.status)).all()
        stats = {st: n for st, n, _ in rows}
        durations = [d for _, _, d in rows if d is not None]
        last = db.scalar(select(AgentExecution).where(AgentExecution.agent_name == name).order_by(AgentExecution.id.desc()))
        out.append({"name": name, "description": desc, "runs": sum(stats.values()), "success": stats.get("success", 0) + stats.get("skipped", 0),
                    "failed": stats.get("failed", 0), "running": stats.get("running", 0),
                    "avg_duration_ms": round(sum(durations) / len(durations)) if durations else None,
                    "last_run": execution_out(last) if last else None})
    return {"items": out, "engine": "HireFlow local engine", "orchestrator": "LangGraph StateGraph"}


@router.get("/agents/graph")
def agent_graph(user: User = Depends(get_current_user)):
    g = GRAPH.get_graph()
    return {"nodes": [n for n in g.nodes], "edges": [{"source": e.source, "target": e.target, "conditional": e.conditional} for e in g.edges]}


@router.get("/agents/executions")
def executions(agent: str | None = None, status: str | None = None, workflow_id: str | None = None,
               page_no: int = Query(1, alias="page", ge=1), page_size: int = Query(50, le=200),
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(AgentExecution)
    if agent:
        stmt = stmt.where(AgentExecution.agent_name == agent)
    if status:
        stmt = stmt.where(AgentExecution.status == status)
    if workflow_id:
        stmt = stmt.where(AgentExecution.workflow_id == workflow_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(AgentExecution.id.desc()).offset((page_no - 1) * page_size).limit(page_size)).all()
    return page([execution_out(e) for e in rows], total, page_no, page_size)


@router.get("/agents/workflows/{workflow_id}")
def workflow_timeline(workflow_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    execs = db.scalars(select(AgentExecution).where(AgentExecution.workflow_id == workflow_id).order_by(AgentExecution.id)).all()
    events = db.scalars(select(AgentEvent).where(AgentEvent.workflow_id == workflow_id).order_by(AgentEvent.id)).all()
    if not execs and not events:
        raise HTTPException(404, "Workflow not found")
    return {"workflow_id": workflow_id, "executions": [execution_out(e) for e in execs], "events": [event_out(e) for e in events]}


@router.get("/agents/events")
def events(after_id: int = 0, limit: int = Query(50, le=200), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(AgentEvent).where(AgentEvent.id > after_id)
    rows = db.scalars(stmt.order_by(AgentEvent.id.desc()).limit(limit)).all()
    return {"items": [event_out(e) for e in reversed(rows)]}


@router.websocket("/agents/ws")
async def agent_ws(ws: WebSocket, token: str = ""):
    """Pushes new agent events in real time. Auth via ?token=<jwt>. Frontend falls back to polling."""
    try:
        decode_token(token)
    except Exception:
        await ws.close(code=4401)
        return
    await ws.accept()
    db = SessionLocal()
    try:
        last = db.scalar(select(func.max(AgentEvent.id))) or 0
        while True:
            db.expire_all()
            rows = db.scalars(select(AgentEvent).where(AgentEvent.id > last).order_by(AgentEvent.id).limit(100)).all()
            if rows:
                last = rows[-1].id
                await ws.send_json({"type": "events", "items": [event_out(e) for e in rows]})
            await asyncio.sleep(1.0)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        db.close()


# ---------------- notifications ----------------
@router.get("/notifications")
def notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.organization_id == user.organization_id)
                      .order_by(Notification.id.desc()).limit(30)).all()
    unread = db.scalar(select(func.count()).select_from(Notification).where(Notification.organization_id == user.organization_id,
                                                                           Notification.is_read.is_(False)))
    return {"unread": unread, "items": [{"id": n.id, "title": n.title, "message": n.message, "link": n.link,
                                         "is_read": n.is_read, "created_at": iso(n.created_at)} for n in rows]}


@router.post("/notifications/read-all")
def read_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.organization_id == user.organization_id, Notification.is_read.is_(False))):
        n.is_read = True
    db.commit()
    return {"ok": True}


# ---------------- settings ----------------
@router.get("/settings")
def get_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    org = db.get(Organization, user.organization_id)
    return {
        "organization": {"id": org.id, "name": org.name, "industry": org.industry, "website": org.website, "timezone": org.timezone},
        "platform": {"engine": "HireFlow local engine (rule-based NLP + weighted scoring)", "orchestrator": "LangGraph",
                     "database": settings.DATABASE_URL.split(":")[0], "max_upload_mb": settings.MAX_UPLOAD_MB,
                     "agents": len(AGENTS), "offline": True},
        "integrations": [
            {"key": "resume_processing", "name": "Resume processing", "status": "active", "detail": "PyMuPDF (PDF) and python-docx (DOCX), on-device"},
            {"key": "email", "name": "Email delivery", "status": "active", "detail": "Approved emails are written to the local outbox (.eml files)"},
            {"key": "calendar", "name": "Interview calendar", "status": "active", "detail": "Built-in HireFlow calendar with conflict checking"},
            {"key": "gmail", "name": "Gmail", "status": "not_connected", "detail": "Optional. Not required - see docs/DEPLOYMENT.md to add a provider"},
            {"key": "google_calendar", "name": "Google Calendar", "status": "not_connected", "detail": "Optional. Not required - see docs/DEPLOYMENT.md"},
        ],
    }


@router.patch("/settings/organization")
def update_org(body: OrgUpdate, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    org = db.get(Organization, user.organization_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(org, k, v)
    audit(db, user, "organization.updated", "organization", org.id)
    db.commit()
    return {"id": org.id, "name": org.name, "industry": org.industry, "website": org.website, "timezone": org.timezone}


@router.get("/settings/audit-logs")
def audit_logs(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    from ..models import AuditLog

    rows = db.scalars(select(AuditLog).where(AuditLog.organization_id == user.organization_id).order_by(AuditLog.id.desc()).limit(100)).all()
    names = {u.id: u.full_name for u in db.scalars(select(User).where(User.organization_id == user.organization_id))}
    return {"items": [{"id": r.id, "action": r.action, "entity_type": r.entity_type, "entity_id": r.entity_id,
                       "user": names.get(r.user_id), "created_at": iso(r.created_at)} for r in rows]}


@router.post("/settings/reset-sample-data")
def reset_sample_data(user: User = Depends(require_admin)):
    from ..seed.sample_data import seed

    return {"ok": True, **seed(reset=True)}
