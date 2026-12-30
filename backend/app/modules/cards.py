"""Card transactions and billing.

Rules (parameters come from the card's product):
- Grace: no interest if the previous statement was paid in full by its due date.
- Otherwise interest = sum of daily balances in the cycle x APR / 365.
- A late fee applies if the previous minimum due was not paid by its due date.
- Tax applies to interest and fees. Minimum due = max(floor, pct x closing), capped at closing.
- A cycle is billed after the previous statement's due date has been assessed or the cycle closed.
"""
from __future__ import annotations

import csv
import io
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from ..core.access import fetch
from ..core.errors import DomainError, NotFound
from ..core.security import Principal, audit
from ..finance import engine
from ..models import Card, CardProduct, CardStatement, CardTransaction, Customer, Organization
from . import ledger

ZERO = engine.ZERO
SIGN = {"purchase": 1, "fee": 1, "interest": 1, "tax": 1, "payment_reversal": 1, "refund": -1, "payment": -1}
SETTLEMENTS = {"payment", "payment_reversal", "refund"}
TRANSITIONS = {"issued": {"active", "closed"}, "active": {"frozen", "closed"}, "frozen": {"active", "closed"}}


def issue(db: Session, principal: Principal, data: dict) -> Card:
    customer = fetch(db, principal, Customer, data["customer_id"], "customers:read")
    if customer.kyc_status != "verified":
        raise DomainError("KYC must be verified before a card is issued")
    product = db.scalar(select(CardProduct).where(CardProduct.id == data["product_id"],
                                                  CardProduct.org_id == principal.org_id))
    if product is None:
        raise NotFound("Card product")
    if data["expiry"] <= data["opened_on"]:
        raise DomainError("Expiry must be after the opening date")
    card = Card(org_id=principal.org_id, **data)
    card.product = product
    db.add(card)
    db.flush()
    audit(db, principal, "card.issued", card, last4=card.last4)
    return card


def change_status(db: Session, principal: Principal, card: Card, status: str) -> None:
    """Staff may make any allowed transition; an owner may only freeze and unfreeze."""
    if not principal.can("cards:write"):
        owner_toggle = (principal.can("cards:freeze:own") and card.customer_id == principal.customer_id
                        and {card.status, status} == {"active", "frozen"})
        if not owner_toggle:
            raise DomainError("You do not have permission to do this", 403)
    if status not in TRANSITIONS.get(card.status, set()):
        raise DomainError(f"A {card.status} card cannot become {status}", 409)
    if status == "closed" and card.balance != 0:
        raise DomainError("Settle the balance to zero before closing the card")
    audit(db, principal, "card.status", card, before=card.status, after=status)
    card.status = status


def minimum_payment(product: CardProduct, balance: Decimal) -> Decimal:
    """The product's monthly minimum on a balance, before capping at the balance."""
    return max(product.min_due_floor, engine.money(balance * product.min_due_pct / 100))


def _csv_safe(value: str) -> str:
    """Stop spreadsheet programs from running text as a formula."""
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def statement_csv(db: Session, card: Card, statement: CardStatement) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    currency = db.get(Organization, card.org_id).currency
    writer.writerow(["date", "type", "description", "category", "amount", "currency"])
    for t in reversed(transactions(db, card, since=statement.cycle_start)):
        if t.txn_date <= statement.cycle_end:
            writer.writerow([t.txn_date, t.kind, _csv_safe(t.description), _csv_safe(t.category), t.amount, currency])
    for field in ("opening_balance", "closing_balance", "minimum_due", "due_date"):
        writer.writerow(["", field, "", "", getattr(statement, field), currency])
    return out.getvalue()


def statements(db: Session, card: Card) -> list[CardStatement]:
    """Newest first."""
    return list(db.scalars(select(CardStatement).where(CardStatement.card_id == card.id,
                                                       CardStatement.org_id == card.org_id)
                           .order_by(CardStatement.cycle_end.desc())))


def latest_statement(db: Session, card: Card) -> CardStatement | None:
    return db.scalar(select(CardStatement).where(CardStatement.card_id == card.id,
                                                 CardStatement.org_id == card.org_id)
                     .order_by(CardStatement.cycle_end.desc()).limit(1))


def transactions(db: Session, card: Card, since: date | None = None) -> list[CardTransaction]:
    """Newest first. Billing passes `since` so its cost does not grow with the card's age."""
    query = select(CardTransaction).where(CardTransaction.card_id == card.id, CardTransaction.org_id == card.org_id)
    if since:
        query = query.where(CardTransaction.txn_date >= since)
    return list(db.scalars(query.order_by(CardTransaction.txn_date.desc(), CardTransaction.created_at.desc())))


def _add(db: Session, card: Card, on: date, kind: str, amount: Decimal, description: str,
         category: str = "other") -> CardTransaction:
    txn = CardTransaction(org_id=card.org_id, card_id=card.id, txn_date=on, kind=kind, amount=amount,
                          description=description, category=category)
    db.add(txn)
    card.balance += SIGN[kind] * amount
    return txn


def check_open_date(db: Session, card: Card, on: date) -> None:
    if on > date.today():
        raise DomainError("Date cannot be in the future")
    if on < card.opened_on:
        raise DomainError("Date is before the card was opened")
    latest = latest_statement(db, card)
    if latest and on <= latest.cycle_end:
        raise DomainError(f"The cycle up to {latest.cycle_end} is already billed; use a later date")


def record_transaction(db: Session, card: Card, on: date, kind: str, amount: Decimal,
                       description: str, category: str) -> CardTransaction:
    amount = engine.money(amount)
    check_open_date(db, card, on)
    if kind == "purchase":
        if card.status != "active":
            raise DomainError(f"Card is {card.status}; purchases are declined", 409)
        if on > card.expiry:
            raise DomainError("Card has expired", 409)
        if card.balance + amount > card.credit_limit:
            raise DomainError("Purchase exceeds the available credit limit")
    txn = _add(db, card, on, kind, amount, description, category)
    db.flush()
    receivable, merchant = [(ledger.CARD_RECEIVABLE, amount)], [(ledger.MERCHANT_PAYABLE, amount)]
    debits, credits = (receivable, merchant) if kind == "purchase" else (merchant, receivable)
    ledger.post(db, card.org_id, on, f"Card {kind}: {description}"[:200], "card", card.id, debits, credits)
    return txn


def apply_payment(db: Session, card: Card, on: date, amount: Decimal, reference: str) -> None:
    check_open_date(db, card, on)
    _add(db, card, on, "payment", amount, f"Payment {reference}", "payment")
    db.flush()


def reverse_payment(db: Session, card: Card, amount: Decimal, reference: str) -> None:
    """Dated in the open cycle, so billed statements are never rewritten."""
    latest = latest_statement(db, card)
    on = max(date.today(), latest.cycle_end + timedelta(days=1)) if latest else date.today()
    _add(db, card, on, "payment_reversal", amount, f"Reversed payment {reference}", "payment")
    db.flush()


def _cycle_end_from(start: date, statement_day: int) -> date:
    candidate = start.replace(day=statement_day)
    return candidate if candidate >= start else engine.add_months(candidate, 1)


def next_cycle(db: Session, card: Card) -> tuple[date, date]:
    latest = latest_statement(db, card)
    start = latest.cycle_end + timedelta(days=1) if latest else card.opened_on
    return start, _cycle_end_from(start, card.statement_day)


def generate_statement(db: Session, card: Card, as_of: date | None = None) -> CardStatement:
    as_of = as_of or date.today()
    start, end = next_cycle(db, card)
    if end >= as_of:
        raise DomainError(f"The current cycle closes on {end}; bill it after that date", 409)
    product = card.product
    previous = latest_statement(db, card)
    history = transactions(db, card, since=start)  # `start` is the day after the previous cycle
    cycle = [t for t in history if start <= t.txn_date <= end]
    opening = previous.closing_balance if previous else ZERO

    late_fee = interest = ZERO
    if previous and previous.closing_balance > 0:
        paid_by_due = sum((-SIGN[t.kind] * t.amount for t in history
                           if t.kind in SETTLEMENTS and previous.cycle_end < t.txn_date <= previous.due_date), ZERO)
        if paid_by_due < previous.closing_balance:
            balance, day, balance_days = opening, start, ZERO
            while day <= end:
                balance += sum((SIGN[t.kind] * t.amount for t in cycle if t.txn_date == day), ZERO)
                balance_days += max(balance, ZERO)
                day += timedelta(days=1)
            interest = engine.money(balance_days * product.apr / 100 / 365)
        if paid_by_due < previous.minimum_due and previous.due_date < as_of:
            late_fee = product.late_fee
    tax = engine.money((late_fee + interest) * product.tax_rate_pct / 100)

    for kind, amount, label, account in (("interest", interest, "Finance charges", ledger.INTEREST_INCOME),
                                         ("fee", late_fee, "Late payment fee", ledger.FEE_INCOME),
                                         ("tax", tax, "Tax on charges", ledger.TAX_PAYABLE)):
        if amount:
            _add(db, card, end, kind, amount, label, "charges")
            ledger.post(db, card.org_id, end, label, "card", card.id,
                        [(ledger.CARD_RECEIVABLE, amount)], [(account, amount)])

    purchases = sum((t.amount for t in cycle if t.kind in {"purchase", "payment_reversal"}), ZERO)
    credits = sum((t.amount for t in cycle if t.kind in {"payment", "refund"}), ZERO)
    other_fees = sum((t.amount for t in cycle if t.kind == "fee"), ZERO)
    closing = opening + purchases - credits + other_fees + late_fee + interest + tax
    minimum = ZERO
    if closing > 0:
        minimum = min(closing, minimum_payment(product, closing))
    statement = CardStatement(
        org_id=card.org_id, card_id=card.id, cycle_start=start, cycle_end=end,
        due_date=end + timedelta(days=product.due_days), opening_balance=opening, purchases=purchases,
        credits=credits, fees=late_fee + other_fees, interest=interest, tax=tax, closing_balance=closing,
        minimum_due=minimum,
    )
    db.add(statement)
    db.flush()
    return statement


def amounts_due(db: Session, card_list: list[Card]) -> dict[str, dict]:
    """What is still owed on each card's latest statement, in two queries for any number of cards.

    Cards with no statement are absent from the result.
    """
    if not card_list:
        return {}
    ids, org_id = [c.id for c in card_list], card_list[0].org_id
    latest = (select(CardStatement.card_id, func.max(CardStatement.cycle_end).label("cycle_end"))
              .where(CardStatement.org_id == org_id, CardStatement.card_id.in_(ids))
              .group_by(CardStatement.card_id).subquery())
    found = db.scalars(select(CardStatement).join(latest, and_(CardStatement.card_id == latest.c.card_id,
                                                              CardStatement.cycle_end == latest.c.cycle_end)))
    by_card = {s.card_id: s for s in found}
    totals = db.execute(
        select(CardTransaction.card_id, CardTransaction.kind, func.sum(CardTransaction.amount))
        .join(latest, CardTransaction.card_id == latest.c.card_id)
        .where(CardTransaction.org_id == org_id, CardTransaction.txn_date > latest.c.cycle_end,
               CardTransaction.kind.in_(SETTLEMENTS))
        .group_by(CardTransaction.card_id, CardTransaction.kind))
    paid: dict[str, Decimal] = {}
    for card_id, kind, amount in totals:
        paid[card_id] = paid.get(card_id, ZERO) - SIGN[kind] * amount
    result = {}
    for card_id, statement in by_card.items():
        total = max(statement.closing_balance - paid.get(card_id, ZERO), ZERO)
        result[card_id] = {"due_date": statement.due_date, "total_due": total,
                           "minimum_due": min(max(statement.minimum_due - paid.get(card_id, ZERO), ZERO), total)}
    return result


def amount_due(db: Session, card: Card) -> dict | None:
    return amounts_due(db, [card]).get(card.id)
