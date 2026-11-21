import time
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User, utcnow
from ..schemas import LoginIn, ProfileUpdate, UserCreate, UserUpdate
from ..security import create_access_token, get_current_user, hash_password, require_admin, verify_password
from ..serializers import user_out
from ..services.audit import audit

router = APIRouter(prefix="/api", tags=["auth & users"])

# Simple in-process brute-force protection: max failed attempts per (email, ip) per window.
MAX_FAILURES, WINDOW_SECONDS = 8, 600
_failures: dict[str, list[float]] = defaultdict(list)


def _throttle_key(email: str, request: Request) -> str:
    return f"{email.lower()}|{request.client.host if request.client else '-'}"


@router.post("/auth/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    key = _throttle_key(body.email, request)
    now = time.monotonic()
    _failures[key] = [t for t in _failures[key] if now - t < WINDOW_SECONDS]
    if len(_failures[key]) >= MAX_FAILURES:
        raise HTTPException(429, "Too many failed sign-in attempts. Please wait 10 minutes and try again.")
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    if not user or not verify_password(body.password, user.hashed_password):
        _failures[key].append(now)
        raise HTTPException(401, "Invalid email or password")
    _failures.pop(key, None)
    if not user.is_active:
        raise HTTPException(403, "Account is disabled")
    user.last_login_at = utcnow()
    audit(db, user, "auth.login", "user", user.id, ip=request.client.host if request.client else None)
    db.commit()
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": user_out(user)}


@router.post("/auth/logout")
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    audit(db, user, "auth.logout", "user", user.id)
    db.commit()
    return {"ok": True}


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.patch("/users/me")
def update_me(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.new_password:
        if not body.current_password or not verify_password(body.current_password, user.hashed_password):
            raise HTTPException(400, "Current password is incorrect")
        user.hashed_password = hash_password(body.new_password)
    if body.full_name:
        user.full_name = body.full_name
    if body.title is not None:
        user.title = body.title
    if body.notification_prefs is not None:
        user.notification_prefs = {k: bool(v) for k, v in body.notification_prefs.items()}
    audit(db, user, "user.profile_updated", "user", user.id)
    db.commit()
    return user_out(user)


@router.get("/users")
def list_users(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).where(User.organization_id == user.organization_id).order_by(User.id)).all()
    return {"items": [user_out(u) for u in rows], "total": len(rows)}


@router.post("/users", status_code=201)
def create_user(body: UserCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(User).where(func.lower(User.email) == body.email.lower())):
        raise HTTPException(409, "A user with this email already exists")
    u = User(organization_id=admin.organization_id, email=body.email.lower(), full_name=body.full_name, role=body.role,
             title=body.title, hashed_password=hash_password(body.password), notification_prefs={})
    db.add(u)
    db.flush()
    audit(db, admin, "user.created", "user", u.id, role=body.role)
    db.commit()
    return user_out(u)


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u or u.organization_id != admin.organization_id:
        raise HTTPException(404, "User not found")
    if u.id == admin.id and (body.is_active is False or (body.role and body.role != "admin")):
        raise HTTPException(400, "You cannot demote or disable your own account")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(u, k, v)
    audit(db, admin, "user.updated", "user", u.id, **body.model_dump(exclude_none=True))
    db.commit()
    return user_out(u)
