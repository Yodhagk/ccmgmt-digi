from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas as s
from ..core.db import get_db
from ..core.errors import DomainError
from ..core.security import Principal, current_principal, require
from ..models import AuditLog
from ..modules import ledger, reporting
from ..serializers import dump, to_json

router = APIRouter()
AUDIT_LIMIT = 200


@router.get("/dashboard", tags=["dashboard"])
def dashboard(p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    result = reporting.dashboard(db, p)
    db.commit()
    return to_json(result)


@router.post("/debt/plan", tags=["debt"])
def debt_plan(body: s.PayoffRequest, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    """Projection only. Cards are assumed to need the product's minimum percentage each month."""
    customer_id = body.customer_id or p.customer_id
    if not customer_id:
        raise DomainError("Choose a customer to plan for")
    return to_json(reporting.debt_plan(db, p, customer_id, body.extra_monthly))


@router.get("/ledger/trial-balance", tags=["ledger"])
def trial_balance(p: Principal = Depends(require("reports:read")), db: Session = Depends(get_db)):
    return to_json(ledger.trial_balance(db, p.org_id))


@router.get("/audit-logs", tags=["admin"])
def audit_logs(p: Principal = Depends(require("audit:read")), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).where(AuditLog.org_id == p.org_id)
                      .order_by(AuditLog.created_at.desc()).limit(AUDIT_LIMIT))
    return [dump(x) for x in rows]
