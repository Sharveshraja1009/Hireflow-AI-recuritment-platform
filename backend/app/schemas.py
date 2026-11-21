"""Pydantic request schemas (validation of all client input)."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["admin", "recruiter", "viewer"] = "recruiter"
    title: str | None = None


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    role: Literal["admin", "recruiter", "viewer"] | None = None
    is_active: bool | None = None
    title: str | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    title: str | None = None
    notification_prefs: dict | None = None
    current_password: str | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=128)


def _clean_skills(v):
    if v is None:
        return v
    out = []
    for s in v:
        s = str(s).strip()
        if s and s.lower() not in [x.lower() for x in out]:
            out.append(s[:60])
    return out[:40]


class JobIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    department: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=120)
    employment_type: str = "Full-time"
    description: str = Field(min_length=20, max_length=20000)
    required_skills: list[str] = []
    preferred_skills: list[str] = []
    min_experience_years: float = Field(default=0, ge=0, le=50)
    education_requirement: str | None = Field(default=None, max_length=255)

    @field_validator("required_skills", "preferred_skills")
    @classmethod
    def _skills(cls, v):
        return _clean_skills(v)


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    department: str | None = None
    location: str | None = None
    employment_type: str | None = None
    description: str | None = Field(default=None, min_length=20, max_length=20000)
    required_skills: list[str] | None = None
    preferred_skills: list[str] | None = None
    min_experience_years: float | None = Field(default=None, ge=0, le=50)
    education_requirement: str | None = None

    @field_validator("required_skills", "preferred_skills")
    @classmethod
    def _skills(cls, v):
        return _clean_skills(v)


class CandidateUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=120)


class ApplyIn(BaseModel):
    job_id: int


class StatusIn(BaseModel):
    status: str
    note: str | None = Field(default=None, max_length=2000)


class ScheduleIn(BaseModel):
    interviewer_name: str = Field(min_length=2, max_length=200)
    interviewer_email: EmailStr | None = None
    duration_minutes: int = Field(default=45, ge=15, le=240)
    mode: Literal["video", "onsite", "phone"] = "video"
    location: str | None = Field(default=None, max_length=255)
    earliest_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=2000)


class ConfirmIn(BaseModel):
    slot_index: int | None = None
    start: datetime | None = None


class CompleteIn(BaseModel):
    feedback: str | None = Field(default=None, max_length=5000)


class DecisionIn(BaseModel):
    approve: bool
    comment: str | None = Field(default=None, max_length=2000)
    subject: str | None = Field(default=None, max_length=255)
    body: str | None = Field(default=None, max_length=20000)


class GenerateCommIn(BaseModel):
    application_id: int
    comm_type: Literal["acknowledgement", "interview_invitation", "follow_up", "interview_reminder"]


class CommUpdate(BaseModel):
    subject: str | None = Field(default=None, min_length=2, max_length=255)
    body: str | None = Field(default=None, min_length=2, max_length=20000)


class OrgUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    industry: str | None = None
    website: str | None = None
    timezone: str | None = None
