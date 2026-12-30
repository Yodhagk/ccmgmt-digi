"""Append-only double-entry ledger."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.errors import DomainError
from ..models import JournalEntry, JournalLine

CASH = "cash_clearing"
LOAN_RECEIVABLE = "loan_receivable"
CARD_RECEIVABLE = "card_receivable"
MERCHANT_PAYABLE = "merchant_settlement"
INTEREST_INCOME = "interest_income"
FEE_INCOME = "fee_income"
TAX_PAYABLE = "tax_payable"


def post(
    db: Session, org_id: str, entry_date: date, description: str, source_type: str, source_id: str,
    debits: list[tuple[str, Decimal]], credits: list[tuple[str, Decimal]], reverses_id: str | None = None,
) -> JournalEntry:
    debits = [(a, v) for a, v in debits if v]
    credits = [(a, v) for a, v in credits if v]
    if not debits or any(v < 0 for _, v in debits + credits):
        raise DomainError("A journal entry needs positive amounts")
    if sum(v for _, v in debits) != sum(v for _, v in credits):
        raise DomainError("Journal entry is not balanced")
    entry = JournalEntry(org_id=org_id, entry_date=entry_date, description=description,
                         source_type=source_type, source_id=source_id, reverses_id=reverses_id)
    entry.lines = [JournalLine(org_id=org_id, account=a, debit=v) for a, v in debits]
    entry.lines += [JournalLine(org_id=org_id, account=a, credit=v) for a, v in credits]
    db.add(entry)
    db.flush()
    return entry


def reverse(db: Session, entry: JournalEntry, entry_date: date, reason: str) -> JournalEntry:
    return post(
        db, entry.org_id, entry_date, f"Reversal: {reason}"[:200], entry.source_type, entry.source_id,
        debits=[(l.account, l.credit) for l in entry.lines],
        credits=[(l.account, l.debit) for l in entry.lines],
        reverses_id=entry.id,
    )


def trial_balance(db: Session, org_id: str) -> list[dict]:
    rows = db.execute(
        select(JournalLine.account, func.sum(JournalLine.debit), func.sum(JournalLine.credit))
        .where(JournalLine.org_id == org_id).group_by(JournalLine.account).order_by(JournalLine.account)
    ).all()
    return [{"account": a, "debit": d, "credit": c, "balance": d - c} for a, d, c in rows]
