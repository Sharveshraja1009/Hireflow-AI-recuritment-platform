"""Model -> JSON dict helpers (kept explicit so no sensitive fields leak, e.g. password hashes)."""
from .models import (AgentEvent, AgentExecution, Application, ApprovalRequest, Candidate, Communication, Interview, Job,
                     MatchingAssessment, Resume, User)
from .services.matcher import RECOMMENDATION_LABELS


def iso(dt):
    return dt.isoformat() if dt else None


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "title": u.title,
            "is_active": u.is_active, "organization_id": u.organization_id, "notification_prefs": u.notification_prefs or {},
            "last_login_at": iso(u.last_login_at), "created_at": iso(u.created_at)}


def job_out(j: Job, counts: dict | None = None) -> dict:
    out = {"id": j.id, "title": j.title, "department": j.department, "location": j.location,
           "employment_type": j.employment_type, "description": j.description, "required_skills": j.required_skills or [],
           "preferred_skills": j.preferred_skills or [], "min_experience_years": j.min_experience_years,
           "education_requirement": j.education_requirement, "status": j.status, "created_at": iso(j.created_at),
           "updated_at": iso(j.updated_at)}
    if counts is not None:
        out.update(counts)
    return out


def requirement_out(r) -> dict | None:
    if not r:
        return None
    return {"required_skills": r.required_skills, "preferred_skills": r.preferred_skills,
            "min_experience_years": r.min_experience_years, "education": r.education,
            "responsibilities": r.responsibilities, "summary": r.summary, "engine": r.engine, "updated_at": iso(r.updated_at)}


def assessment_out(a: MatchingAssessment | None) -> dict | None:
    if not a:
        return None
    return {"id": a.id, "application_id": a.application_id, "overall_score": a.overall_score,
            "required_coverage": a.required_coverage, "preferred_coverage": a.preferred_coverage,
            "experience_alignment": a.experience_alignment, "education_alignment": a.education_alignment,
            "matched_required": a.matched_required, "matched_preferred": a.matched_preferred,
            "missing_required": a.missing_required, "missing_preferred": a.missing_preferred, "evidence": a.evidence,
            "explanation": a.explanation, "uncertainties": a.uncertainties, "recommendation": a.recommendation,
            "recommendation_label": RECOMMENDATION_LABELS.get(a.recommendation, a.recommendation),
            "scoring_weights": a.scoring_weights, "engine": a.engine, "created_at": iso(a.created_at)}


def candidate_brief(c: Candidate) -> dict:
    p = c.profile
    return {"id": c.id, "full_name": c.full_name, "email": c.email, "phone": c.phone, "location": c.location,
            "headline": p.headline if p else None, "skills": (p.skills if p else []) or [],
            "total_experience_years": p.total_experience_years if p else None, "created_at": iso(c.created_at)}


def application_out(a: Application, with_candidate=True, with_job=True) -> dict:
    latest = a.assessments[-1] if a.assessments else None
    out = {"id": a.id, "candidate_id": a.candidate_id, "job_id": a.job_id, "status": a.status,
           "workflow_id": a.workflow_id, "workflow_stage": a.workflow_stage, "recommendation": a.recommendation,
           "recommendation_label": RECOMMENDATION_LABELS.get(a.recommendation or "", None),
           "recommendation_summary": a.recommendation_summary, "recruiter_notes": a.recruiter_notes,
           "score": latest.overall_score if latest else None, "assessment": assessment_out(latest),
           "created_at": iso(a.created_at), "updated_at": iso(a.updated_at)}
    if with_candidate:
        out["candidate"] = candidate_brief(a.candidate)
    if with_job:
        out["job"] = {"id": a.job.id, "title": a.job.title, "department": a.job.department, "status": a.job.status}
    return out


def resume_out(r: Resume) -> dict:
    return {"id": r.id, "candidate_id": r.candidate_id, "original_filename": r.original_filename, "file_type": r.file_type,
            "size_bytes": r.size_bytes, "status": r.status, "error": r.error, "page_count": r.page_count,
            "target_job_id": r.target_job_id, "workflow_id": r.workflow_id, "created_at": iso(r.created_at),
            "candidate_name": r.candidate.full_name if r.candidate else None}


def interview_out(i: Interview) -> dict:
    a = i.application
    return {"id": i.id, "application_id": i.application_id, "status": i.status, "proposed_slots": i.proposed_slots,
            "scheduled_start": iso(i.scheduled_start), "scheduled_end": iso(i.scheduled_end),
            "duration_minutes": i.duration_minutes, "interviewer_name": i.interviewer_name,
            "interviewer_email": i.interviewer_email, "mode": i.mode, "location": i.location, "notes": i.notes,
            "feedback": i.feedback, "calendar_provider": i.calendar_provider, "created_at": iso(i.created_at),
            "candidate": {"id": a.candidate.id, "full_name": a.candidate.full_name, "email": a.candidate.email} if a else None,
            "job": {"id": a.job.id, "title": a.job.title} if a else None}


def communication_out(c: Communication, names: dict | None = None) -> dict:
    return {"id": c.id, "application_id": c.application_id, "candidate_id": c.candidate_id, "comm_type": c.comm_type,
            "recipient": c.recipient, "subject": c.subject, "body": c.body, "status": c.status, "provider": c.provider,
            "provider_message_id": c.provider_message_id, "sent_at": iso(c.sent_at), "error": c.error,
            "created_at": iso(c.created_at), "candidate_name": (names or {}).get(c.candidate_id)}


def approval_out(a: ApprovalRequest, app: Application | None = None) -> dict:
    out = {"id": a.id, "application_id": a.application_id, "approval_type": a.approval_type, "target_id": a.target_id,
           "status": a.status, "requested_by_agent": a.requested_by_agent, "summary": a.summary, "payload": a.payload,
           "decided_by_id": a.decided_by_id, "decided_at": iso(a.decided_at), "comment": a.comment,
           "created_at": iso(a.created_at)}
    if app:
        out["candidate"] = {"id": app.candidate.id, "full_name": app.candidate.full_name}
        out["job"] = {"id": app.job.id, "title": app.job.title}
    return out


def execution_out(e: AgentExecution) -> dict:
    return {"id": e.id, "workflow_id": e.workflow_id, "application_id": e.application_id, "resume_id": e.resume_id,
            "agent_name": e.agent_name, "status": e.status, "current_task": e.current_task, "summary": e.summary,
            "tool_invocations": e.tool_invocations, "engine": e.engine, "attempts": e.attempts, "error": e.error,
            "started_at": iso(e.started_at), "finished_at": iso(e.finished_at), "duration_ms": e.duration_ms}


def event_out(e: AgentEvent) -> dict:
    return {"id": e.id, "execution_id": e.execution_id, "workflow_id": e.workflow_id, "agent_name": e.agent_name,
            "event_type": e.event_type, "message": e.message, "created_at": iso(e.created_at)}


def page(items: list, total: int, page_no: int, size: int) -> dict:
    return {"items": items, "total": total, "page": page_no, "page_size": size}
