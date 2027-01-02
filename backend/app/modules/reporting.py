"""Read models across cards and loans. Query counts do not grow with the number of accounts."""
from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.access import fetch, scoped
from ..core.security import Principal
from ..finance import engine
from ..models import Card, CardTransaction, Customer, Installment, Loan
from . import cards, loans

ZERO = engine.ZERO
UPCOMING_LIMIT = 8
SPENDING_MONTHS = 3


def portfolio(db: Session, principal: Principal, customer_id: str | None = None):
    """The open cards and active loans the caller may see, optionally for one customer."""
    card_query, loan_query = scoped(principal, Card, "cards:read"), scoped(principal, Loan, "loans:read")
    if customer_id:
        fetch(db, principal, Customer, customer_id, "customers:read")
        card_query = card_query.where(Card.customer_id == customer_id)
        loan_query = loan_query.where(Loan.customer_id == customer_id)
    return (list(db.scalars(card_query.where(Card.status != "closed"))),
            list(db.scalars(loan_query.where(Loan.status == "active"))))


def _dues(db: Session, card_list: list[Card], loan_list: list[Loan], today: date):
    """Next payment per account and the total overdue. Assesses late fees as a side effect."""
    upcoming, overdue = [], ZERO
    pending = loans.pending_installments(db, loan_list, today)
    for loan in loan_list:
        rows = pending.get(loan.id, [])
        loans.assess_late_fees(db, loan, today, rows)
        open_rows = [r for r in rows if r.outstanding > 0]
        overdue += sum((r.outstanding for r in open_rows if r.due_date < today), ZERO)
        if open_rows:
            row = open_rows[0]
            upcoming.append({"type": "loan", "id": loan.id, "label": f"{loan.loan_type.replace('_', ' ')} loan EMI",
                             "due_date": row.due_date, "amount": row.outstanding})
    amounts = cards.amounts_due(db, card_list)
    for card in card_list:
        due = amounts.get(card.id)
        if due and due["total_due"] > 0:
            upcoming.append({"type": "card", "id": card.id, "label": f"Card •••• {card.last4}",
                             "due_date": due["due_date"], "amount": due["total_due"]})
            if due["due_date"] < today:
                overdue += due["minimum_due"]
    return sorted(upcoming, key=lambda u: u["due_date"])[:UPCOMING_LIMIT], overdue


def _interest_paid(db: Session, org_id: str, loan_ids: list[str]):
    return db.scalar(select(func.sum(Installment.interest_paid)).where(
        Installment.org_id == org_id, Installment.loan_id.in_(loan_ids))) or ZERO


def _spending(db: Session, org_id: str, card_ids: list[str], since: date) -> list[dict]:
    rows = db.execute(select(CardTransaction.category, func.sum(CardTransaction.amount)).where(
        CardTransaction.org_id == org_id, CardTransaction.card_id.in_(card_ids),
        CardTransaction.kind == "purchase", CardTransaction.txn_date >= since,
    ).group_by(CardTransaction.category)).all()
    return [{"category": c, "amount": v} for c, v in sorted(rows, key=lambda r: -r[1])]


def dashboard(db: Session, principal: Principal) -> dict:
    """Returns Decimals. The caller commits, because late fees may have been assessed."""
    card_list, loan_list = portfolio(db, principal)
    today = date.today()
    upcoming, overdue = _dues(db, card_list, loan_list, today)
    limit = sum((c.credit_limit for c in card_list), ZERO)
    card_balance = sum((c.balance for c in card_list), ZERO)
    own_view = principal.customer_id and not principal.can("loans:read")
    customer = db.get(Customer, principal.customer_id) if own_view else None
    return {
        "total_outstanding": sum((x.outstanding_principal for x in loan_list), ZERO) + max(card_balance, ZERO),
        "credit_limit": limit, "available_credit": max(limit - card_balance, ZERO),
        "utilization_pct": engine.utilization(card_balance, limit),
        "active_cards": sum(c.status == "active" for c in card_list), "active_loans": len(loan_list),
        "monthly_emi": sum((x.emi for x in loan_list), ZERO), "overdue": overdue,
        "interest_paid": _interest_paid(db, principal.org_id, [x.id for x in loan_list]),
        "monthly_income": customer.monthly_income if customer else None,
        "monthly_expenses": customer.monthly_expenses if customer else None,
        "spending": _spending(db, principal.org_id, [c.id for c in card_list],
                              engine.add_months(today, -SPENDING_MONTHS)),
        "upcoming": upcoming,
    }


def debt_plan(db: Session, principal: Principal, customer_id: str, extra_monthly) -> dict:
    """Projection only. Cards are assumed to need the product's minimum percentage each month."""
    card_list, loan_list = portfolio(db, principal, customer_id)
    debts = [engine.Debt(f"{x.loan_type.replace('_', ' ')} loan {x.id[:4]}", x.outstanding_principal,
                         x.annual_rate, x.emi) for x in loan_list]
    debts += [engine.Debt(f"Card {c.last4}", c.balance, c.product.apr, cards.minimum_payment(c.product, c.balance))
              for c in card_list if c.balance > 0]
    plans = [engine.payoff_plan(debts, extra_monthly if name != "minimum" else ZERO, name, date.today())
             for name in ("minimum", "snowball", "avalanche")] if debts else []
    return {
        "debts": [{"name": d.name, "balance": d.balance, "annual_rate": d.annual_rate_pct,
                   "minimum_payment": d.minimum_payment} for d in debts],
        "plans": plans,
    }
