from __future__ import annotations

from sqlalchemy.orm import Session

from ..core.security import Principal, audit
from ..models import Customer
from . import identity


def create(db: Session, principal: Principal, data: dict) -> Customer:
    email, password = data["email"].lower(), data.pop("portal_password")
    user_id = None
    if password:
        identity.ensure_email_free(db, email, "This email already has a login")
        user_id = identity.add_user(db, principal.org_id, email, data["full_name"], password, "customer").id
    customer = Customer(org_id=principal.org_id, user_id=user_id, **{**data, "email": email})
    db.add(customer)
    db.flush()
    audit(db, principal, "customer.created", customer)
    return customer


def set_kyc(db: Session, principal: Principal, customer: Customer, status: str) -> None:
    customer.kyc_status = status
    audit(db, principal, "customer.kyc", customer, status=status)
