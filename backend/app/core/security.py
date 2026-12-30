from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import timedelta

import bcrypt
import jwt
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AuditLog, Customer, User
from .config import get_settings
from .db import get_db, now
from .errors import DomainError
from .rbac import permissions_for

COOKIE = "finedge_session"
# Per-process limiter. Move to Redis before running more than one API instance.
_failures: dict[str, list[float]] = {}
MAX_FAILURES, WINDOW_SECONDS, MAX_TRACKED_KEYS = 5, 300, 10_000


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def check_rate_limit(key: str) -> None:
    cutoff = time.monotonic() - WINDOW_SECONDS
    recent = [t for t in _failures.pop(key, []) if t > cutoff]
    if recent:
        _failures[key] = recent
    if len(recent) >= MAX_FAILURES:
        raise DomainError("Too many failed sign-in attempts. Try again in a few minutes.", 429)


def record_failure(key: str) -> None:
    now_seconds = time.monotonic()
    if len(_failures) >= MAX_TRACKED_KEYS:
        for stale in [k for k, times in _failures.items() if times[-1] <= now_seconds - WINDOW_SECONDS]:
            del _failures[stale]
    _failures.setdefault(key, []).append(now_seconds)


def clear_failures(key: str) -> None:
    _failures.pop(key, None)


def create_token(user: User) -> str:
    settings = get_settings()
    claims = {"sub": user.id, "ver": user.token_version,
              "exp": now() + timedelta(minutes=settings.access_token_minutes)}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


@dataclass
class Principal:
    user: User
    customer_id: str | None
    permissions: set[str]

    @property
    def org_id(self) -> str:
        return self.user.org_id

    def can(self, permission: str) -> bool:
        return permission in self.permissions


def current_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    header = request.headers.get("authorization", "")
    bearer = header[7:] if header.lower().startswith("bearer ") else None
    token = bearer or request.cookies.get(COOKIE)
    if not token:
        raise DomainError("Sign in required", 401)
    # Cookie-authenticated writes need a custom header, which cross-site forms cannot send.
    if not bearer and request.method not in {"GET", "HEAD", "OPTIONS"}:
        if request.headers.get("x-requested-with") != "finedge":
            raise DomainError("Cross-site request refused", 403)
    try:
        claims = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"],
                            options={"require": ["sub", "exp"]})
    except jwt.PyJWTError:
        raise DomainError("Your session has expired. Sign in again.", 401)
    user = db.get(User, claims["sub"])
    if not user or not user.is_active or not user.email_verified or user.token_version != claims.get("ver"):
        raise DomainError("Your session is no longer valid. Sign in again.", 401)
    customer_id = db.scalar(select(Customer.id).where(Customer.user_id == user.id, Customer.org_id == user.org_id))
    return Principal(user, customer_id, permissions_for(user.role))


def require(*any_of: str):
    def dependency(principal: Principal = Depends(current_principal)) -> Principal:
        if not any(principal.can(p) for p in any_of):
            raise DomainError("You do not have permission to do this", 403)
        return principal

    return dependency


def audit(db: Session, principal: Principal, action: str, entity, /, **detail) -> None:
    db.add(AuditLog(
        org_id=principal.org_id, actor_id=principal.user.id, actor_email=principal.user.email,
        action=action, entity_type=type(entity).__name__, entity_id=entity.id,
        detail={k: str(v) for k, v in detail.items()},
    ))
