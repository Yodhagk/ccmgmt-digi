from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas as s
from ..core.access import fetch, scoped
from ..core.db import get_db
from ..core.errors import DomainError, NotFound
from ..core.security import Principal, current_principal, require
from ..models import Customer, Loan, Payment
from ..modules import loans
from ..serializers import dump, to_json
from .common import calc

router = APIRouter(tags=["loans"])


@router.get("/loans")
def list_loans(p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    found = list(db.scalars(scoped(p, Loan, "loans:read").order_by(Loan.created_at.desc())))
    names = dict(db.execute(select(Customer.id, Customer.full_name).where(
        Customer.org_id == p.org_id, Customer.id.in_({x.customer_id for x in found}))).all())
    return [{**dump(x), "customer_name": names[x.customer_id]} for x in found]


@router.post("/loans", status_code=201)
def apply_loan(body: s.LoanApply, p: Principal = Depends(require("loans:write", "loans:apply:own")),
               db: Session = Depends(get_db)):
    if not p.can("loans:write") and body.customer_id != p.customer_id:
        raise DomainError("You can only apply for yourself", 403)
    customer = db.scalar(select(Customer).where(Customer.id == body.customer_id, Customer.org_id == p.org_id))
    if customer is None:
        raise NotFound("Customer")
    loan = calc(loans.apply, db, p, customer, body.model_dump(exclude={"customer_id"}))
    db.commit()
    return dump(loan)


@router.get("/loans/{loan_id}")
def get_loan(loan_id: str, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    loan = fetch(db, p, Loan, loan_id, "loans:read")
    loans.assess_late_fees(db, loan, date.today())
    db.commit()
    customer = db.get(Customer, loan.customer_id)
    history = db.scalars(select(Payment).where(Payment.loan_id == loan.id, Payment.org_id == p.org_id)
                         .order_by(Payment.paid_on.desc(), Payment.created_at.desc()))
    return {**dump(loan), "customer_name": customer.full_name, "kyc_status": customer.kyc_status,
            "schedule": [dump(r, "outstanding") for r in loans.schedule(db, loan)],
            "payments": [dump(x) for x in history]}


@router.post("/loans/{loan_id}/decision")
def decide_loan(loan_id: str, body: s.Decision, p: Principal = Depends(require("loans:approve")),
                db: Session = Depends(get_db)):
    loan = fetch(db, p, Loan, loan_id, "loans:read")
    loans.decide(db, p, loan, body.approve, body.note)
    db.commit()
    return dump(loan)


@router.post("/loans/{loan_id}/disburse")
def disburse_loan(loan_id: str, body: s.Disburse, p: Principal = Depends(require("loans:disburse")),
                  db: Session = Depends(get_db)):
    loan = fetch(db, p, Loan, loan_id, "loans:read")
    calc(loans.disburse, db, p, loan, body.disbursed_on, body.first_due)
    db.commit()
    return dump(loan)


@router.get("/loans/{loan_id}/foreclosure-quote")
def quote(loan_id: str, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    loan = fetch(db, p, Loan, loan_id, "loans:read")
    loans.assess_late_fees(db, loan, date.today())
    result = loans.foreclosure_quote(db, loan, date.today())
    db.commit()
    return to_json(result)
