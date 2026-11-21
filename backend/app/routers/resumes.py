from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Job, Resume, User
from ..security import get_current_user, require_recruiter
from ..serializers import page, resume_out
from ..services import documents
from ..services.audit import audit
from ..workflow.graph import new_workflow_id, run_workflow_background

router = APIRouter(prefix="/api/resumes", tags=["resumes"])
MAX_FILES = 25


def get_resume(db, user, rid) -> Resume:
    r = db.get(Resume, rid)
    if not r or r.organization_id != user.organization_id:
        raise HTTPException(404, "Resume not found")
    return r


@router.post("/upload")
async def upload(background: BackgroundTasks, files: list[UploadFile] = File(...), job_id: int | None = Form(None),
                 user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"At most {MAX_FILES} files per upload")
    if job_id is not None:
        job = db.get(Job, job_id)
        if not job or job.organization_id != user.organization_id:
            raise HTTPException(404, "Job not found")
        if job.status != "open":
            raise HTTPException(400, "Cannot upload to an archived job")
    results = []
    for f in files:
        name = (f.filename or "resume").replace("\\", "/").split("/")[-1][:200]
        data = await f.read(documents.settings.max_upload_bytes + 1)
        try:
            ftype = documents.validate_upload(name, data)
        except documents.DocumentError as exc:
            results.append({"filename": name, "status": "rejected", "error": str(exc)})
            continue
        digest = documents.sha256(data)
        dup = db.scalar(select(Resume).where(Resume.organization_id == user.organization_id, Resume.sha256 == digest,
                                             Resume.status.notin_(["duplicate", "failed"])))
        if dup:
            results.append({"filename": name, "status": "duplicate", "duplicate_of": dup.id,
                            "candidate_id": dup.candidate_id, "error": f"Identical file already uploaded ({dup.original_filename})"})
            continue
        r = Resume(organization_id=user.organization_id, original_filename=name, stored_filename=documents.store_file(data, ftype),
                   file_type=ftype, size_bytes=len(data), sha256=digest, uploaded_by_id=user.id, target_job_id=job_id,
                   workflow_id=new_workflow_id())
        db.add(r)
        db.flush()
        audit(db, user, "resume.uploaded", "resume", r.id, filename=name, job_id=job_id)
        db.commit()
        background.add_task(run_workflow_background, "screening", resume_id=r.id, job_id=job_id, workflow_id=r.workflow_id)
        results.append({"filename": name, "status": "queued", "resume_id": r.id, "workflow_id": r.workflow_id})
    return {"results": results}


@router.get("")
def list_resumes(status: str | None = None, page_no: int = Query(1, alias="page", ge=1), page_size: int = Query(25, le=200),
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Resume).where(Resume.organization_id == user.organization_id)
    if status:
        stmt = stmt.where(Resume.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Resume.created_at.desc(), Resume.id.desc()).offset((page_no - 1) * page_size).limit(page_size)).all()
    return page([resume_out(r) for r in rows], total, page_no, page_size)


@router.get("/status")
def statuses(ids: str = Query(..., description="comma-separated resume ids"), user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    id_list = [int(x) for x in ids.split(",") if x.strip().isdigit()][:100]
    rows = db.scalars(select(Resume).where(Resume.id.in_(id_list), Resume.organization_id == user.organization_id)).all()
    return {"items": [resume_out(r) for r in rows]}


@router.get("/{rid}")
def resume_detail(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = get_resume(db, user, rid)
    return {**resume_out(r), "raw_text": r.raw_text}


@router.get("/{rid}/file")
def resume_file(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = get_resume(db, user, rid)
    path = documents.file_path(r.stored_filename)
    if not path.exists():
        raise HTTPException(404, "File missing from storage")
    media = "application/pdf" if r.file_type == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    audit(db, user, "resume.viewed", "resume", r.id)
    db.commit()
    return FileResponse(path, media_type=media, filename=r.original_filename,
                        content_disposition_type="inline" if r.file_type == "pdf" else "attachment")


@router.post("/{rid}/reprocess")
def reprocess(rid: int, background: BackgroundTasks, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    r = get_resume(db, user, rid)
    if r.status == "duplicate":
        raise HTTPException(400, "Duplicate resumes are not re-processed")
    r.status = "uploaded"
    r.error = None
    r.workflow_id = new_workflow_id()
    db.commit()
    background.add_task(run_workflow_background, "screening", resume_id=r.id, job_id=r.target_job_id, workflow_id=r.workflow_id)
    return resume_out(r)
