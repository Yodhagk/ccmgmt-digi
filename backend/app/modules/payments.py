"""Manual payment recording. No money moves here: staff record payments already received.

Online collection stays disabled until a licensed payment provider is integrated.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy.orm.exc import StaleDataError

from ..core.errors import DomainError
from ..core.security import Principal, audit
from ..finance import engine
from ..models import Card, JournalEntry, Loan, Payment
from . import cards, ledger, loans


def _digest(data: dict, target_id: str) -> str:
    return hashlib.sha256(json.dumps({**data, "target": target_id}, sort_keys=True, default=str).encode()).hexdigest()


def _replay(db: Session, org_id: str, key: str, digest: str) -> Payment | None:
    existing = db.scalar(select(Payment).where(Payment.org_id == org_id, Payment.idempotency_key == key))
    if existing and existing.request_hash != digest:
        raise DomainError("Idempotency key was already used for a different payment", 409)
    return existing


def _refuse_used_reference(db: Session, org_id: str, data: dict) -> None:
    if db.scalar(select(Payment.id).where(
            Payment.org_id == org_id, Payment.method == data["method"],
            Payment.reference == data["reference"], Payment.status == "recorded")):
        raise DomainError("A payment with this method and reference is already recorded", 409)


def record_and_commit(db: Session, principal: Principal, target: Loan | Card, data: dict, key: str) -> Payment:
    """`record` in its own transaction, giving the right answer when an identical or clashing request wins.

    The checks in `record` cannot see a request that has not committed yet; the database rejects the
    loser's write, and this turns that rejection into the replayed payment or a clear refusal.
    """
    org_id, digest = principal.org_id, _digest(data, target.id)
    try:
        payment = record(db, principal, target, data, key)
        db.commit()
        return payment
    except (IntegrityError, StaleDataError):
        db.rollback()
        winner = _replay(db, org_id, key, digest)
        if winner:
            return winner
        _refuse_used_reference(db, org_id, data)
        raise


def record(db: Session, principal: Principal, target: Loan | Card, data: dict, key: str) -> Payment:
    """Idempotent: replaying a key returns the original payment; reusing it for other data fails."""
    digest = _digest(data, target.id)
    existing = _replay(db, principal.org_id, key, digest)
    if existing:
        return existing
    _refuse_used_reference(db, principal.org_id, data)

    amount, paid_on = engine.money(data["amount"]), data["paid_on"]
    if paid_on > date.today():
        raise DomainError("Payment date cannot be in the future")
    is_loan = isinstance(target, Loan)
    kind = data.get("kind", "installment") if is_loan else "card"
    if is_loan:
        if target.status != "active":
            raise DomainError(f"Loan is {target.status}; payments are not accepted", 409)
        if paid_on < target.disbursed_on:
            raise DomainError("Payment date is before disbursement")
        newer = db.scalar(select(Payment.id).where(Payment.loan_id == target.id, Payment.status == "recorded",
                                                   Payment.paid_on > paid_on).limit(1))
        if newer:
            raise DomainError("A later payment exists; payments must be recorded in date order", 409)
        loans.assess_late_fees(db, target, paid_on)

    # Always bump the account's version, so two simultaneous payments cannot both succeed.
    flag_modified(target, "status")
    payment = Payment(
        org_id=principal.org_id, customer_id=target.customer_id, kind=kind, method=data["method"],
        reference=data["reference"], amount=amount, paid_on=paid_on, idempotency_key=key, request_hash=digest,
        recorded_by=principal.user.id, loan_id=target.id if is_loan else None,
        card_id=None if is_loan else target.id,
    )
    if is_loan:
        if kind == "prepayment":
            totals = loans.apply_prepayment(db, target, payment, data.get("prepay_option") or "reduce_tenure")
        elif kind == "foreclosure":
            totals = loans.apply_foreclosure(db, target, payment)
        else:
            totals = loans.apply_installment_payment(db, target, payment)
        credits = [(loans.INCOME_ACCOUNT[c], v) for c, v in totals.items()]
    else:
        cards.apply_payment(db, target, paid_on, amount, payment.reference)
        credits = [(ledger.CARD_RECEIVABLE, amount)]
    entry = ledger.post(db, principal.org_id, paid_on, f"Payment {payment.reference}",
                        "loan" if is_loan else "card", target.id, [(ledger.CASH, amount)], credits)
    payment.journal_entry_id = entry.id
    db.add(payment)
    db.flush()
    audit(db, principal, "payment.recorded", payment, amount=amount, kind=kind)
    return payment


def reverse(db: Session, principal: Principal, payment: Payment, reason: str) -> None:
    if payment.status != "recorded":
        raise DomainError("Payment is already reversed", 409)
    if payment.loan_id:
        if payment.kind != "installment":
            raise DomainError("Prepayments and foreclosures rebuild the schedule and cannot be reversed here", 409)
        later = db.scalars(select(Payment).where(Payment.loan_id == payment.loan_id, Payment.status == "recorded",
                                                 Payment.id != payment.id)).all()
        if any((p.paid_on, p.created_at) > (payment.paid_on, payment.created_at) for p in later):
            raise DomainError("Reverse the most recent payment on this loan first", 409)
        loans.reverse_installment_payment(db, db.get(Loan, payment.loan_id), payment)
    else:
        cards.reverse_payment(db, db.get(Card, payment.card_id), payment.amount, payment.reference)
    ledger.reverse(db, db.get(JournalEntry, payment.journal_entry_id), date.today(), reason)
    payment.status = "reversed"
    audit(db, principal, "payment.reversed", payment, reason=reason)
