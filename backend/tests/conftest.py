import os
import shutil
import tempfile
from pathlib import Path

import pytest

TMP = Path(tempfile.mkdtemp(prefix="hireflow-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(TMP / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(TMP / "uploads")
os.environ["AUTO_SEED_SAMPLE_DATA"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-0123456789"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.seed.resume_files import CANDIDATES, generate  # noqa: E402

ADMIN = {"email": "admin@hireflow.ai", "password": "HireFlow@2026"}


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
    shutil.rmtree(TMP, ignore_errors=True)


@pytest.fixture(scope="session")
def auth(client):
    r = client.post("/api/auth/login", json=ADMIN)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def sample_files():
    out = TMP / "samples"
    pdf = generate(CANDIDATES[0], 1, out)   # Aarav Menon - full stack, PDF
    docx = generate(CANDIDATES[1], 2, out)  # Meera Iyer - full stack, DOCX
    return {"pdf": pdf, "docx": docx}


JOB = {
    "title": "Senior Full-Stack Engineer",
    "department": "Engineering",
    "location": "Remote",
    "description": "Build our platform.\n\nResponsibilities:\n- Build React UIs\n- Build APIs\n\nRequirements:\n"
                   "- 5+ years experience\n- React, TypeScript, Node.js, PostgreSQL\n\nNice to have:\n- Docker, AWS",
    "required_skills": ["React", "TypeScript", "Node.js", "PostgreSQL"],
    "preferred_skills": ["Docker", "AWS"],
    "min_experience_years": 5,
    "education_requirement": "Bachelor's degree in Computer Science",
}


@pytest.fixture(scope="session")
def job(client, auth):
    r = client.post("/api/jobs", json=JOB, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()
