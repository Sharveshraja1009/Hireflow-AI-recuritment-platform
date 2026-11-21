"""Seed / reset the sample workspace.

Every assessment and agent log is produced by actually running the LangGraph workflow
over generated resume files - nothing is hard-coded.

Usage:  python -m app.seed.sample_data [--reset]
"""
import argparse
import logging
import random
import shutil
from datetime import timedelta

from sqlalchemy import select

from ..config import PROJECT_DIR, settings
from ..database import Base, SessionLocal, engine
from ..models import Application, ApprovalRequest, AppStatus, Candidate, Interview, Job, Organization, Resume, User, utcnow
from ..security import hash_password
from ..services import documents
from ..services.pipeline import confirm_interview, decide_communication, decide_shortlist, request_interview, update_status
from ..workflow.graph import run_workflow
from .resume_files import CANDIDATES, UPLOAD_SAMPLES, generate

log = logging.getLogger("hireflow.seed")

JOBS = {
    "fullstack": dict(
        title="Senior Full-Stack Engineer", department="Engineering", location="Bengaluru (Hybrid)",
        required_skills=["React", "TypeScript", "Node.js", "PostgreSQL", "REST APIs"],
        preferred_skills=["Docker", "AWS", "GraphQL", "Testing"], min_experience_years=5,
        education_requirement="Bachelor's degree in Computer Science or related field",
        description=(
            "We are hiring a Senior Full-Stack Engineer to build our recruiting analytics platform. "
            "You will own features from database to UI.\n\n"
            "Responsibilities:\n- Design and build React + TypeScript interfaces\n- Build Node.js REST APIs backed by PostgreSQL\n"
            "- Mentor engineers and review code\n- Improve reliability and test coverage\n\n"
            "Requirements:\n- 5+ years of professional software development\n- Strong React, TypeScript and Node.js\n"
            "- PostgreSQL and REST API design\n- Bachelor's degree in Computer Science or related field\n\n"
            "Nice to have:\n- Docker and AWS\n- GraphQL\n- Automated testing (Jest)"
        )),
    "ml": dict(
        title="Machine Learning Engineer", department="AI Platform", location="Bengaluru",
        required_skills=["Python", "Machine Learning", "PyTorch", "SQL"],
        preferred_skills=["NLP", "LLMs", "Docker", "AWS", "Spark"], min_experience_years=3,
        education_requirement="Bachelor's or Master's degree in Computer Science, AI or related field",
        description=(
            "Join our AI Platform team to build models that power candidate and job intelligence.\n\n"
            "Responsibilities:\n- Train and evaluate ML models in Python and PyTorch\n- Build data pipelines with SQL\n"
            "- Deploy models to production\n\nRequirements:\n- 3+ years in machine learning\n- Python, PyTorch, SQL\n\n"
            "Preferred:\n- NLP and LLMs\n- Docker, AWS, Spark"
        )),
    "data": dict(
        title="Data Analyst", department="Business Intelligence", location="Delhi NCR",
        required_skills=["SQL", "Excel", "Power BI", "Data Analysis"],
        preferred_skills=["Python", "Tableau", "Pandas"], min_experience_years=2,
        education_requirement="Bachelor's degree in any quantitative field",
        description=(
            "We are looking for a Data Analyst to turn hiring and business data into insights.\n\n"
            "Responsibilities:\n- Build Power BI dashboards\n- Write SQL to answer business questions\n- Present findings to stakeholders\n\n"
            "Requirements:\n- 2+ years of analytics experience\n- SQL, Excel, Power BI\n\nNice to have:\n- Python / Pandas\n- Tableau"
        )),
    "devops": dict(
        title="DevOps Engineer", department="Infrastructure", location="Remote (India)",
        required_skills=["AWS", "Docker", "Kubernetes", "Terraform", "CI/CD", "Linux"],
        preferred_skills=["Python", "Go", "GCP"], min_experience_years=4,
        education_requirement="Bachelor's degree in Engineering",
        description=(
            "Own our cloud infrastructure and developer platform.\n\n"
            "Responsibilities:\n- Operate Kubernetes on AWS\n- Manage infrastructure as code with Terraform\n- Maintain CI/CD pipelines\n\n"
            "Requirements:\n- 4+ years in DevOps / SRE\n- AWS, Docker, Kubernetes, Terraform, CI/CD, Linux\n\n"
            "Preferred:\n- Python or Go scripting\n- GCP experience"
        )),
}

SAMPLE_DIR = PROJECT_DIR / "sample_resumes"


def reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    up = documents.upload_dir()
    for f in up.glob("*"):
        if f.is_file():
            f.unlink()
    outbox = documents.upload_dir().parent / "outbox"
    if outbox.exists():
        shutil.rmtree(outbox, ignore_errors=True)


def ensure_admin(db) -> User:
    user = db.scalar(select(User).where(User.email == settings.ADMIN_EMAIL))
    if user:
        return user
    org = db.scalar(select(Organization)) or Organization(name="Nimbus Technologies", industry="Software", website="https://nimbus.example.com")
    db.add(org)
    db.flush()
    user = User(organization_id=org.id, email=settings.ADMIN_EMAIL, full_name="Asha Raman", title="Head of Talent Acquisition",
                hashed_password=hash_password(settings.ADMIN_PASSWORD), role="admin",
                notification_prefs={"email_digest": True, "approval_alerts": True, "agent_failures": True})
    db.add(user)
    db.commit()
    return user


def seed(reset: bool = True) -> dict:
    if reset:
        reset_database()
    else:
        Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    rng = random.Random(42)
    try:
        admin = ensure_admin(db)
        org_id = admin.organization_id
        db.add_all([
            User(organization_id=org_id, email="recruiter@hireflow.ai", full_name="Kabir Shah", title="Senior Recruiter",
                 hashed_password=hash_password("Recruiter@2026"), role="recruiter", notification_prefs={"approval_alerts": True}),
            User(organization_id=org_id, email="viewer@hireflow.ai", full_name="Isha Bose", title="Hiring Manager",
                 hashed_password=hash_password("Viewer@2026"), role="viewer", notification_prefs={}),
        ])
        jobs = {}
        for key, spec in JOBS.items():
            j = Job(organization_id=org_id, created_by_id=admin.id, **spec)
            db.add(j)
            jobs[key] = j
        db.add(Job(organization_id=org_id, created_by_id=admin.id, title="UI/UX Designer", department="Design", status="archived",
                   location="Bengaluru", description="Design delightful recruiter experiences.\n\nRequirements:\n- Figma\n- UI/UX Design",
                   required_skills=["Figma", "UI/UX Design"], preferred_skills=[], min_experience_years=2))
        db.commit()

        # files for live upload during presentations
        for i, c in enumerate(UPLOAD_SAMPLES):
            generate(c, 900 + i, SAMPLE_DIR)

        gen_dir = documents.upload_dir().parent / "generated"
        for i, c in enumerate(CANDIDATES):
            path = generate(c, i + 1, gen_dir)
            data = path.read_bytes()
            ftype = documents.validate_upload(path.name, data)
            r = Resume(organization_id=org_id, original_filename=path.name, stored_filename=documents.store_file(data, ftype),
                       file_type=ftype, size_bytes=len(data), sha256=documents.sha256(data), uploaded_by_id=admin.id,
                       target_job_id=jobs[c["job"]].id)
            db.add(r)
            db.commit()
            run_workflow(db, "screening", resume_id=r.id, job_id=jobs[c["job"]].id)
        shutil.rmtree(gen_dir, ignore_errors=True)

        # Cross-apply two strong candidates to a second job via the "match" phase
        for name, key in (("Ananya Rao", "data"), ("Vikram Das", "devops")):
            cand = db.scalar(select(Candidate).where(Candidate.full_name == name))
            if cand:
                run_workflow(db, "match", candidate_id=cand.id, job_id=jobs[key].id, resume_id=cand.profile.resume_id)

        _advance_pipeline(db, admin)
        _backdate(db, rng)
        return {"candidates": db.query(Candidate).count(), "applications": db.query(Application).count()}
    finally:
        db.close()


def _advance_pipeline(db, admin):
    """Act as the recruiter on the highest-scoring candidates to show every pipeline stage."""
    apps = db.scalars(select(Application)).all()
    ranked = sorted(apps, key=lambda a: a.assessments[-1].overall_score if a.assessments else 0, reverse=True)
    plan = ["hired", "offer_stage", "interview_completed", "interview_scheduled", "interview_scheduled", "interview_proposed",
            "shortlisted", "withdrawn"]
    for app, target in zip(ranked, plan):
        approval = db.scalar(select(ApprovalRequest).where(ApprovalRequest.application_id == app.id,
                                                           ApprovalRequest.approval_type == "shortlist", ApprovalRequest.status == "pending"))
        if approval:
            decide_shortlist(db, admin, approval, True, "Strong alignment with role requirements")
        if target == "withdrawn":
            update_status(db, admin, app, AppStatus.WITHDRAWN, "Candidate accepted another offer")
            continue
        if target == "shortlisted":
            continue
        request_interview(db, admin, app, {"interviewer_name": "Kabir Shah", "interviewer_email": "recruiter@hireflow.ai",
                                           "duration_minutes": 45, "mode": "video"})
        if target == "interview_proposed":
            continue
        iv = db.scalar(select(Interview).where(Interview.application_id == app.id).order_by(Interview.id.desc()))
        confirm_interview(db, admin, iv, 0)
        comm_appr = db.scalar(select(ApprovalRequest).where(ApprovalRequest.application_id == app.id,
                                                            ApprovalRequest.approval_type == "communication",
                                                            ApprovalRequest.status == "pending")
                              .order_by(ApprovalRequest.id.desc()))
        if comm_appr:
            decide_communication(db, admin, comm_appr, True)
        if target == "interview_scheduled":
            continue
        update_status(db, admin, app, AppStatus.INTERVIEW_COMPLETED, "Positive technical interview")
        if target == "offer_stage" or target == "hired":
            update_status(db, admin, app, AppStatus.OFFER, "Offer prepared")
        if target == "hired":
            update_status(db, admin, app, AppStatus.HIRED, "Offer accepted")
    # approve a handful of acknowledgements so the outbox has history
    for appr in db.scalars(select(ApprovalRequest).where(ApprovalRequest.approval_type == "communication",
                                                         ApprovalRequest.status == "pending")).all()[:6]:
        decide_communication(db, admin, appr, True)


def _backdate(db, rng):
    """Spread historic records over the last 8 weeks so analytics have a time dimension."""
    now = utcnow()
    for cand in db.scalars(select(Candidate)).all():
        offset = timedelta(days=rng.randint(3, 56), hours=rng.randint(0, 9))
        cand.created_at = now - offset
        for r in cand.resumes:
            r.created_at = cand.created_at
        for a in cand.applications:
            a.created_at = cand.created_at + timedelta(minutes=5)
            for m in a.assessments:
                m.created_at = a.created_at
    db.commit()


def run_migrations():
    """Apply Alembic migrations (stamps databases that were created before migrations existed)."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    from ..config import BACKEND_DIR

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["configure_logger"] = False
    tables = set(inspect(engine).get_table_names())
    if "users" in tables and "alembic_version" not in tables:
        command.stamp(cfg, "head")
    command.upgrade(cfg, "head")


def ensure_seeded():
    """Called at startup: migrate the schema and seed sample data on a fresh database."""
    run_migrations()
    db = SessionLocal()
    try:
        empty = db.scalar(select(User)) is None
    finally:
        db.close()
    if empty:
        if settings.AUTO_SEED_SAMPLE_DATA:
            log.info("Fresh database - loading sample workspace")
            seed(reset=False)
        else:
            db = SessionLocal()
            ensure_admin(db)
            db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    p = argparse.ArgumentParser()
    p.add_argument("--reset", action="store_true", help="drop all data and rebuild the sample workspace")
    args = p.parse_args()
    print(seed(reset=True))
