from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas as s
from ..core.config import get_settings
from ..core.db import get_db
from ..core.errors import DomainError
from ..core.security import (COOKIE, Principal, audit, check_rate_limit, clear_failures, create_token,
                            current_principal, record_failure, require, verify_password)
from ..models import Organization, User
from ..modules import identity
from ..serializers import dump

router = APIRouter()


def _session_cookie(response: Response, user: User) -> str:
    settings = get_settings()
    token = create_token(user)
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=not settings.is_dev,
                        max_age=settings.access_token_minutes * 60)
    return token


@router.post("/auth/register", status_code=201, tags=["auth"])
def register(body: s.Register, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    identity.ensure_email_free(db, email, "An account with this email already exists")
    org = Organization(name=body.organization_name)
    db.add(org)
    db.flush()
    user = identity.add_user(db, org.id, email, body.full_name, body.password, "org_admin")
    db.commit()
    return {"access_token": _session_cookie(response, user)}


@router.post("/auth/login", tags=["auth"])
def login(body: s.Login, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    key = f"{email}|{request.client.host if request.client else ''}"
    check_rate_limit(key)
    user = db.scalar(select(User).where(User.email == email))
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        record_failure(key)
        raise DomainError("Incorrect email or password", 401)
    clear_failures(key)
    return {"access_token": _session_cookie(response, user)}


@router.post("/auth/logout", status_code=204, tags=["auth"])
def logout(response: Response, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    db.get(User, p.user.id).token_version += 1
    db.commit()
    response.delete_cookie(COOKIE)


@router.get("/auth/me", tags=["auth"])
def me(p: Principal = Depends(current_principal)):
    return {"id": p.user.id, "email": p.user.email, "full_name": p.user.full_name, "role": p.user.role,
            "customer_id": p.customer_id, "permissions": sorted(p.permissions)}


@router.get("/users", tags=["admin"])
def list_users(p: Principal = Depends(require("users:write")), db: Session = Depends(get_db)):
    return [dump(u) for u in db.scalars(select(User).where(User.org_id == p.org_id).order_by(User.full_name))]


@router.post("/users", status_code=201, tags=["admin"])
def create_user(body: s.UserCreate, p: Principal = Depends(require("users:write")), db: Session = Depends(get_db)):
    email = body.email.lower()
    identity.ensure_email_free(db, email, "This email is already in use")
    user = identity.add_user(db, p.org_id, email, body.full_name, body.password, body.role)
    audit(db, p, "user.created", user, role=body.role)
    db.commit()
    return dump(user)
