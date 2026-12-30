from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from .. import schemas as s
from ..core.access import fetch, scoped
from ..core.db import get_db
from ..core.security import Principal, current_principal, require
from ..models import Card, Loan, Payment
from ..modules import payments
from ..serializers import dump
from .common import calc

router = APIRouter(tags=["payments"])


def _record(db: Session, p: Principal, target: Loan | Card, body: s.PaymentCreate, key: str) -> dict:
    payment = calc(payments.record, db, p, target, body.model_dump(), key)
    db.commit()
    return dump(payment)


@router.post("/loans/{loan_id}/payments", status_code=201)
def pay_loan(loan_id: str, body: s.PaymentCreate, idempotency_key: str = Header(min_length=8, max_length=80),
             p: Principal = Depends(require("payments:write")), db: Session = Depends(get_db)):
    return _record(db, p, fetch(db, p, Loan, loan_id, "loans:read"), body, idempotency_key)


@router.post("/cards/{card_id}/payments", status_code=201)
def pay_card(card_id: str, body: s.PaymentCreate, idempotency_key: str = Header(min_length=8, max_length=80),
             p: Principal = Depends(require("payments:write")), db: Session = Depends(get_db)):
    return _record(db, p, fetch(db, p, Card, card_id, "cards:read"), body, idempotency_key)


@router.get("/payments")
def list_payments(p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    rows = db.scalars(scoped(p, Payment, "payments:read").order_by(Payment.paid_on.desc(), Payment.created_at.desc()))
    return [dump(x) for x in rows]


@router.post("/payments/{payment_id}/reverse")
def reverse_payment(payment_id: str, body: s.Reason, p: Principal = Depends(require("payments:write")),
                    db: Session = Depends(get_db)):
    payment = fetch(db, p, Payment, payment_id, "payments:read")
    payments.reverse(db, p, payment, body.reason)
    db.commit()
    return dump(payment)
