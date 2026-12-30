from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas as s
from ..core.config import get_settings
from ..core.db import get_db
from ..core.errors import DomainError
from ..core.security import (COOKIE, Principal, audit, check_rate_limit, clear_failures, create_token,
                            current_principal, record_failure, require, verify_password)
from ..models import CurrencyRule, Customer, Organization, User
from ..modules import identity, verification
from ..serializers import dump

router = APIRouter()


def _session_cookie(request: Request, response: Response, user: User) -> dict:
    settings = get_settings()
    token = create_token(user)
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=not settings.is_dev,
                        max_age=settings.access_token_minutes * 60)
    if request.headers.get("x-requested-with") == "finedge":
        return {"authenticated": True}
    return {"access_token": token}


@router.get("/currencies", tags=["profiles"])
def currencies(db: Session = Depends(get_db)):
    return [dump(rule) for rule in db.scalars(select(CurrencyRule).order_by(CurrencyRule.code))]


@router.post("/auth/register", status_code=201, tags=["auth"])
def register(body: s.Register, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    identity.ensure_email_free(db, email, "An account with this email already exists")
    personal = body.account_type == "individual"
    if not db.get(CurrencyRule, body.currency):
        raise DomainError("Choose a supported currency", 422)
    org = Organization(currency=body.currency, name=body.organization_name or body.full_name, account_type=body.account_type)
    db.add(org)
    db.flush()
    user = identity.add_user(db, org.id, email, body.full_name, body.password,
                             "customer" if personal else "org_admin", body.employee_id)
    if personal:
        db.add(Customer(org_id=org.id, user_id=user.id, email=email, full_name=user.full_name))
    audit(db, Principal(user, None, set()), "account.registered", user, account_type=org.account_type)
    response.delete_cookie(COOKIE)
    return verification.issue(db, user)


@router.post("/auth/resend", tags=["auth"])
def resend(body: s.Challenge, db: Session = Depends(get_db)):
    return verification.resend_code(db, body.challenge)


@router.post("/auth/verify", tags=["auth"])
def verify(body: s.Confirm, request: Request, response: Response, db: Session = Depends(get_db)):
    user = verification.consume(db, body.challenge, body.code)
    audit(db, Principal(user, None, set()), "email.verified", user)
    db.commit()
    return _session_cookie(request, response, user)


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
    if not user.email_verified:
        response.delete_cookie(COOKIE)
        return verification.issue(db, user)
    return _session_cookie(request, response, user)


@router.post("/auth/logout", status_code=204, tags=["auth"])
def logout(response: Response, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    db.get(User, p.user.id).token_version += 1
    db.commit()
    response.delete_cookie(COOKIE)


@router.get("/auth/me", tags=["auth"])
def me(p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    org = db.get(Organization, p.org_id)
    rule = db.get(CurrencyRule, org.currency)
    return {"currency": org.currency, "locale": rule.locale, "email_verified": p.user.email_verified,
            "account_type": org.account_type, "workspace_name": org.name, "workspace_id": org.id,
            "employee_id": p.user.employee_id, "id": p.user.id, "email": p.user.email, "full_name": p.user.full_name, "role": p.user.role,
            "customer_id": p.customer_id, "permissions": sorted(p.permissions)}


@router.get("/users", tags=["admin"])
def list_users(p: Principal = Depends(require("users:write")), db: Session = Depends(get_db)):
    return [dump(u) for u in db.scalars(select(User).where(User.org_id == p.org_id).order_by(User.full_name))]


@router.post("/users", status_code=201, tags=["admin"])
def create_user(body: s.UserCreate, p: Principal = Depends(require("users:write")), db: Session = Depends(get_db)):
    email = body.email.lower()
    identity.ensure_email_free(db, email, "This email is already in use")
    user = identity.add_user(db, p.org_id, email, body.full_name, body.password, body.role, body.employee_id)
    audit(db, p, "user.created", user, role=body.role)
    db.commit()
    return dump(user)
