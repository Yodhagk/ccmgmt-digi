from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import DomainError
from ..core.security import hash_password
from ..models import User


def ensure_email_free(db: Session, email: str, message: str) -> None:
    if db.scalar(select(User.id).where(User.email == email)):
        raise DomainError(message, 409)


def add_user(db: Session, org_id: str, email: str, full_name: str, password: str, role: str) -> User:
    """The only way the API creates a login. Flushes so the caller can use the id."""
    user = User(org_id=org_id, email=email, full_name=full_name, role=role, password_hash=hash_password(password))
    db.add(user)
    db.flush()
    return user
