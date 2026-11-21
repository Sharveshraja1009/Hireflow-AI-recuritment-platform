"""Agent 2 - Resume Intelligence Agent: extracts a structured candidate profile."""
from sqlalchemy import func, select

from ..models import Candidate, CandidateProfile, Resume
from ..services import documents
from ..services.resume_parser import parse_resume
from .runtime import ENGINE, AgentContext, agent_node

NAME = "Resume Intelligence Agent"


@agent_node(NAME, "Extract structured candidate profile")
def intelligence_agent(ctx: AgentContext, state: dict) -> dict:
    db = ctx.db
    resume = db.get(Resume, state["resume_id"])
    resume.status = "extracting"
    db.flush()

    ctx.task("Extracting document text")
    data = documents.file_path(resume.stored_filename).read_bytes()
    lib = "pymupdf" if resume.file_type == "pdf" else "python_docx"
    try:
        text, pages = documents.extract_text(data, resume.file_type)
    except documents.DocumentError as exc:
        resume.status = "failed"
        resume.error = str(exc)
        db.commit()
        raise
    ctx.tool(f"{lib}.extract_text", f"{len(text):,} characters from {pages} page(s)")
    if len(text.strip()) < 40:
        resume.status = "failed"
        resume.error = "No readable text found (the file may be a scanned image or empty)."
        db.commit()
        raise documents.DocumentError(resume.error)
    resume.raw_text = text
    resume.page_count = pages

    ctx.task("Parsing sections, skills, experience and education")
    p = parse_resume(text)
    ctx.tool(
        "resume_parser.parse",
        f"{len(p['skills'])} skills, {len(p['experience'])} roles, {len(p['education'])} education entries",
        missing=p["missing_fields"],
    )

    ctx.task("Storing candidate profile")
    candidate = db.get(Candidate, resume.candidate_id) if resume.candidate_id else None
    if candidate is None and p["email"]:
        candidate = db.scalar(
            select(Candidate).where(
                Candidate.organization_id == resume.organization_id, func.lower(Candidate.email) == p["email"].lower()
            )
        )
        if candidate:
            ctx.tool("candidate_store.match_email", f"Linked to existing candidate #{candidate.id}")
    if candidate is None:
        candidate = Candidate(organization_id=resume.organization_id, full_name=p["full_name"] or f"Unnamed candidate (resume #{resume.id})")
        db.add(candidate)
    candidate.full_name = p["full_name"] or candidate.full_name
    candidate.email = p["email"] or candidate.email
    candidate.phone = p["phone"] or candidate.phone
    candidate.location = p["location"] or candidate.location
    candidate.linkedin = p["linkedin"] or candidate.linkedin
    db.flush()
    resume.candidate_id = candidate.id

    prof = candidate.profile or CandidateProfile(candidate_id=candidate.id)
    for key in ("headline", "summary", "skills", "education", "experience", "projects", "certifications", "achievements",
                "total_experience_years", "missing_fields"):
        setattr(prof, key, p[key])
    prof.resume_id = resume.id
    prof.engine = ENGINE
    db.add(prof)
    resume.status = "extracted"
    resume.error = None
    db.flush()

    missing = f"; missing: {', '.join(p['missing_fields'])}" if p["missing_fields"] else ""
    return {
        "candidate_id": candidate.id,
        "profile": {"skills": p["skills"], "years": p["total_experience_years"]},
        "_summary": f"Profile stored for {candidate.full_name}: {len(p['skills'])} skills, "
        f"{p['total_experience_years']} yrs experience{missing}",
    }
