"""The single place where tenant and ownership scoping is applied to reads."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .errors import DomainError, NotFound
from .security import Principal


def scoped(principal: Principal, model, read_permission: str):
    """Query limited to the caller's organization, and to their own rows unless permitted."""
    query = select(model).where(model.org_id == principal.org_id)
    if principal.can(read_permission):
        return query
    if principal.can("self:read") and principal.customer_id:
        column = model.id if model.__name__ == "Customer" else model.customer_id
        return query.where(column == principal.customer_id)
    raise DomainError("You do not have permission to view this", 403)


def fetch(db: Session, principal: Principal, model, entity_id: str, read_permission: str):
    entity = db.scalar(scoped(principal, model, read_permission).where(model.id == entity_id))
    if entity is None:
        raise NotFound(model.__name__)
    return entity
