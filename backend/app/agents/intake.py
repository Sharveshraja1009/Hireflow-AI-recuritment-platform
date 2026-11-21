"""Agent 1 - Resume Intake Agent: validates, de-duplicates and forwards stored documents."""
from sqlalchemy import select

from ..models import Resume
from ..services import documents
from .runtime import AgentContext, agent_node

NAME = "Resume Intake Agent"


@agent_node(NAME, "Validate and register uploaded resume")
def intake_agent(ctx: AgentContext, state: dict) -> dict:
    db = ctx.db
    resume = db.get(Resume, state["resume_id"])
    if resume is None:
        raise ValueError(f"Resume {state['resume_id']} not found")
    resume.workflow_id = ctx.workflow_id

    ctx.task("Verifying stored file")
    path = documents.file_path(resume.stored_filename)
    if not path.exists():
        raise FileNotFoundError("Stored resume file is missing")
    data = path.read_bytes()
    ctx.tool("file_store.read", f"Read {len(data):,} bytes", file=resume.original_filename)

    ctx.task("Validating format, size and signature")
    try:
        ftype = documents.validate_upload(resume.original_filename, data)
    except documents.DocumentError as exc:
        resume.status = "failed"
        resume.error = str(exc)
        ctx.tool("validator.check", f"Rejected: {exc}")
        return {"halt": True, "_status": "failed", "_summary": f"Rejected {resume.original_filename}: {exc}"}
    ctx.tool("validator.check", f"Valid {ftype.upper()} within {documents.settings.MAX_UPLOAD_MB} MB limit")

    ctx.task("Checking for duplicate documents")
    dup = db.scalar(
        select(Resume).where(
            Resume.sha256 == resume.sha256,
            Resume.organization_id == resume.organization_id,
            Resume.id != resume.id,
            Resume.status.notin_(["duplicate", "failed"]),
        )
    )
    ctx.tool("dedupe.sha256_lookup", "Duplicate found" if dup else "No duplicate", sha256=resume.sha256[:16])
    if dup:
        resume.status = "duplicate"
        resume.error = f"Identical to resume #{dup.id} ({dup.original_filename})"
        resume.candidate_id = resume.candidate_id or dup.candidate_id
        return {
            "halt": True,
            "duplicate_of": dup.id,
            "candidate_id": dup.candidate_id,
            "_summary": f"Duplicate of resume #{dup.id}; not re-processed",
        }

    resume.status = "validated"
    return {"_summary": f"Validated {resume.original_filename} ({ftype.upper()}, {resume.size_bytes:,} bytes); forwarded for extraction"}
