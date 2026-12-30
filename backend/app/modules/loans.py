"""Loan origination and servicing.

Rules: interest is monthly-rest and recognised when received. Payments are applied to the
oldest installment first: penalty, then interest, then principal. At most one installment
may be paid ahead; larger amounts are prepayments that rebuild the schedule.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..core.errors import DomainError
from ..core.security import Principal, audit
from ..finance import engine
from ..models import Customer, Installment, Loan, Payment, PaymentAllocation
from . import ledger

ZERO = engine.ZERO
COMPONENTS = ("penalty", "interest", "principal")
INCOME_ACCOUNT = {"penalty": ledger.FEE_INCOME, "interest": ledger.INTEREST_INCOME,
                  "principal": ledger.LOAN_RECEIVABLE}


def schedule(db: Session, loan: Loan) -> list[Installment]:
    return list(db.scalars(select(Installment).where(Installment.loan_id == loan.id,
                                                     Installment.org_id == loan.org_id)
                           .order_by(Installment.number)))


def pending_installments(db: Session, loan_list: list[Loan], as_of: date) -> dict[str, list[Installment]]:
    """For each loan, in one query and ordered by number, only the unpaid rows a summary can act on:
    those due by `as_of`, any carrying an unpaid late fee, and the next one.

    A home loan has hundreds of rows; loading them all made the dashboard's memory grow with tenure.
    """
    result: dict[str, list[Installment]] = {}
    if not loan_list:
        return result
    unpaid = (Installment.principal_due + Installment.interest_due + Installment.penalty_due
              > Installment.principal_paid + Installment.interest_paid + Installment.penalty_paid)
    scope = (Installment.org_id == loan_list[0].org_id, Installment.loan_id.in_([x.id for x in loan_list]), unpaid)
    upcoming = (select(Installment.loan_id, func.min(Installment.number).label("number"))
                .where(*scope).group_by(Installment.loan_id).subquery())
    rows = db.scalars(select(Installment)
                      .outerjoin(upcoming, and_(upcoming.c.loan_id == Installment.loan_id,
                                                upcoming.c.number == Installment.number))
                      .where(*scope, or_(Installment.due_date <= as_of,
                                         Installment.penalty_due > Installment.penalty_paid,
                                         upcoming.c.number.is_not(None)))
                      .order_by(Installment.loan_id, Installment.number))
    for row in rows:
        result.setdefault(row.loan_id, []).append(row)
    return result


def monthly_obligations(db: Session, customer: Customer) -> Decimal:
    emis = db.scalars(select(Loan.emi).where(Loan.customer_id == customer.id, Loan.status == "active"))
    return sum(emis, ZERO)


def apply(db: Session, principal: Principal, customer: Customer, data: dict) -> Loan:
    amount = engine.money(data["principal"])
    instalment = engine.emi(amount, data["annual_rate"], data["tenure_months"], data["method"])
    dti = engine.debt_to_income(monthly_obligations(db, customer) + instalment, customer.monthly_income)
    loan = Loan(org_id=principal.org_id, customer_id=customer.id, emi=instalment, dti_pct=dti,
                created_by=principal.user.id, **{**data, "principal": amount})
    db.add(loan)
    db.flush()
    audit(db, principal, "loan.applied", loan, principal=amount)
    return loan


def decide(db: Session, principal: Principal, loan: Loan, approve: bool, note: str) -> None:
    if loan.status != "applied":
        raise DomainError(f"Only applications can be decided; this loan is {loan.status}", 409)
    if loan.created_by == principal.user.id:
        raise DomainError("Maker-checker: you cannot decide an application you created", 403)
    customer = db.get(Customer, loan.customer_id)
    if customer.user_id == principal.user.id:
        raise DomainError("You cannot decide your own loan", 403)
    if approve and customer.kyc_status != "verified":
        raise DomainError("KYC must be verified before approval")
    loan.status = "approved" if approve else "rejected"
    loan.decided_by, loan.decision_note = principal.user.id, note
    audit(db, principal, f"loan.{loan.status}", loan, note=note)


def _write_schedule(db: Session, loan: Loan, rows: list, start_number: int = 1) -> None:
    for offset, row in enumerate(rows):
        db.add(Installment(org_id=loan.org_id, loan_id=loan.id, number=start_number + offset,
                           due_date=row.due_date, principal_due=row.principal, interest_due=row.interest))


def disburse(db: Session, principal: Principal, loan: Loan, on: date, first_due: date | None) -> None:
    if loan.status != "approved":
        raise DomainError(f"Only approved loans can be disbursed; this loan is {loan.status}", 409)
    if on > date.today():
        raise DomainError("Disbursement date cannot be in the future")
    first_due = first_due or engine.add_months(on, 1)
    if not on < first_due <= on + timedelta(days=62):
        raise DomainError("First due date must be within two months after disbursement")
    rows = engine.amortize(loan.principal, loan.annual_rate, loan.tenure_months, first_due, loan.method)
    _write_schedule(db, loan, rows)
    loan.status, loan.disbursed_on, loan.outstanding_principal = "active", on, loan.principal
    ledger.post(db, loan.org_id, on, "Loan disbursement", "loan", loan.id,
                debits=[(ledger.LOAN_RECEIVABLE, loan.principal)], credits=[(ledger.CASH, loan.principal)])
    audit(db, principal, "loan.disbursed", loan, amount=loan.principal)


def assess_late_fees(db: Session, loan: Loan, as_of: date, rows: list[Installment] | None = None) -> None:
    """Charge the late fee once per installment unpaid after its grace period.

    `as_of` may be earlier than a previous run (a payment received on time but entered late):
    an uncollected fee that was not yet chargeable on that date is withdrawn.
    """
    if loan.status != "active" or not loan.late_fee:
        return
    for row in schedule(db, loan) if rows is None else rows:
        chargeable = row.due_date + timedelta(days=loan.grace_days) < as_of
        if not chargeable and not row.penalty_paid:
            row.penalty_due = ZERO
        elif chargeable and not row.penalty_due and row.outstanding > 0:
            row.penalty_due = loan.late_fee
    db.flush()


def accrued_interest(loan: Loan, rows: list[Installment], as_of: date) -> Decimal:
    """Interest earned in the running period, pro-rated by days, not yet paid."""
    upcoming = next((r for r in rows if r.due_date > as_of), None)
    if upcoming is None:
        return ZERO
    start = engine.add_months(upcoming.due_date, -1)
    if upcoming.number == 1 and loan.disbursed_on:
        start = loan.disbursed_on
    days = (upcoming.due_date - start).days
    elapsed = min(max((as_of - start).days, 0), days)
    earned = engine.money(upcoming.interest_due * elapsed / days)
    return max(earned - upcoming.interest_paid, ZERO)


def foreclosure_quote(db: Session, loan: Loan, as_of: date) -> dict:
    if loan.status != "active":
        raise DomainError("Only active loans can be foreclosed", 409)
    rows = schedule(db, loan)
    due = [r for r in rows if r.due_date <= as_of]
    interest = sum((r.interest_due - r.interest_paid for r in due), ZERO) + accrued_interest(loan, rows, as_of)
    penalty = sum((r.penalty_due - r.penalty_paid for r in rows), ZERO)
    return {"as_of": as_of, "principal": loan.outstanding_principal, "interest": interest, "penalty": penalty,
            "total": loan.outstanding_principal + interest + penalty}


def apply_installment_payment(db: Session, loan: Loan, payment: Payment) -> dict[str, Decimal]:
    rows = [r for r in schedule(db, loan) if r.outstanding > 0]
    due = [r for r in rows if r.due_date <= payment.paid_on]
    ceiling = rows[: len(due) + 1]
    maximum = sum((r.outstanding for r in ceiling), ZERO)
    if payment.amount > maximum:
        raise DomainError(f"Amount exceeds dues plus one installment ({maximum}). Use prepayment or foreclosure.")
    remaining, totals = payment.amount, {c: ZERO for c in COMPONENTS}
    for row in ceiling:
        for component in COMPONENTS:
            owed = getattr(row, f"{component}_due") - getattr(row, f"{component}_paid")
            part = min(owed, remaining)
            if part <= 0:
                continue
            setattr(row, f"{component}_paid", getattr(row, f"{component}_paid") + part)
            payment.allocations.append(PaymentAllocation(org_id=loan.org_id, installment_id=row.id,
                                                         component=component, amount=part))
            totals[component] += part
            remaining -= part
    loan.outstanding_principal -= totals["principal"]
    _close_if_repaid(loan, payment.paid_on)
    return totals


def apply_prepayment(db: Session, loan: Loan, payment: Payment, option: str) -> dict[str, Decimal]:
    rows = schedule(db, loan)
    if loan.method != "reducing":
        raise DomainError("Part-prepayment is only supported on reducing-balance loans; use foreclosure")
    if any(r.outstanding > 0 and r.due_date <= payment.paid_on for r in rows):
        raise DomainError("Clear the amounts already due before prepaying")
    future = [r for r in rows if r.due_date > payment.paid_on]
    if any(r.principal_paid or r.interest_paid for r in future):
        raise DomainError("An installment is already part-paid ahead; prepay after its due date")
    if payment.amount >= loan.outstanding_principal:
        raise DomainError("This repays the whole loan; use foreclosure")
    new_principal = loan.outstanding_principal - payment.amount
    first_due, number, months = future[0].due_date, future[0].number, len(future)
    new_rows = engine.amortize(new_principal, loan.annual_rate, months, first_due,
                               payment=loan.emi if option == "reduce_tenure" else None)
    for row in future:
        db.delete(row)
    db.flush()
    _write_schedule(db, loan, new_rows, number)
    if option == "reduce_emi":
        loan.emi = engine.emi(new_principal, loan.annual_rate, months)
    loan.outstanding_principal = new_principal
    payment.allocations.append(PaymentAllocation(org_id=loan.org_id, component="principal", amount=payment.amount))
    return {"penalty": ZERO, "interest": ZERO, "principal": payment.amount}


def apply_foreclosure(db: Session, loan: Loan, payment: Payment) -> dict[str, Decimal]:
    quote = foreclosure_quote(db, loan, payment.paid_on)
    if payment.amount != quote["total"]:
        raise DomainError(f"Foreclosure requires exactly {quote['total']} on {payment.paid_on}")
    for row in schedule(db, loan):
        row.principal_paid, row.penalty_paid = row.principal_due, row.penalty_due
        # Unearned interest is waived, so the row's interest is cut to what was collected.
        if row.due_date <= payment.paid_on:
            row.interest_paid = row.interest_due
        else:
            row.interest_due = row.interest_paid
    totals = {c: quote[c] for c in COMPONENTS}
    for component, amount in totals.items():
        if amount:
            payment.allocations.append(PaymentAllocation(org_id=loan.org_id, component=component, amount=amount))
    loan.outstanding_principal = ZERO
    _close_if_repaid(loan, payment.paid_on)
    return totals


def _close_if_repaid(loan: Loan, on: date) -> None:
    if loan.outstanding_principal == 0:
        loan.status, loan.closed_on = "closed", on


def reverse_installment_payment(db: Session, loan: Loan, payment: Payment) -> None:
    for allocation in payment.allocations:
        row = db.get(Installment, allocation.installment_id)
        attribute = f"{allocation.component}_paid"
        setattr(row, attribute, getattr(row, attribute) - allocation.amount)
        if allocation.component == "principal":
            loan.outstanding_principal += allocation.amount
    loan.status, loan.closed_on = "active", None
