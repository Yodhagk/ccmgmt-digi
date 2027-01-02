from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import JSON, Date, ForeignKey, Index, String, UniqueConstraint, event, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .core.db import Base, Entity, Money, Rate, TenantEntity

ZERO = Decimal("0.00")


class CurrencyRule(Base):
    __tablename__ = "currency_rules"
    code: Mapped[str] = mapped_column(String(3), primary_key=True)
    locale: Mapped[str] = mapped_column(String(16))


class EmailChallenge(Base):
    __tablename__ = "email_challenges"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    challenge: Mapped[str] = mapped_column(String(64), unique=True)
    digest: Mapped[str] = mapped_column(String(64))
    sent: Mapped[int]
    failures: Mapped[int]


class Organization(Entity, Base):
    currency: Mapped[str] = mapped_column(String(3), default="INR", server_default="INR")
    __tablename__ = "organizations"
    account_type: Mapped[str] = mapped_column(String(16), default="workspace", server_default="workspace")
    name: Mapped[str] = mapped_column(String(120))


class User(TenantEntity, Base):
    __tablename__ = "users"
    email_verified: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    __table_args__ = (Index("uq_users_org_employee", "org_id", "employee_id", unique=True),)
    employee_id: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(40))
    is_active: Mapped[bool] = mapped_column(default=True)
    token_version: Mapped[int] = mapped_column(default=0)


class Customer(TenantEntity, Base):
    __tablename__ = "customers"
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    monthly_income: Mapped[Decimal] = mapped_column(Money, default=ZERO)
    monthly_expenses: Mapped[Decimal] = mapped_column(Money, default=ZERO)
    kyc_status: Mapped[str] = mapped_column(String(20), default="pending")


class CardProduct(TenantEntity, Base):
    """Issuer-specific billing rules. Every card is billed from its product's settings."""

    __tablename__ = "card_products"
    name: Mapped[str] = mapped_column(String(120))
    issuer_name: Mapped[str] = mapped_column(String(120))
    card_type: Mapped[str] = mapped_column(String(20), default="credit")
    apr: Mapped[Decimal] = mapped_column(Rate)
    min_due_pct: Mapped[Decimal] = mapped_column(Rate, default=Decimal("5"))
    min_due_floor: Mapped[Decimal] = mapped_column(Money, default=Decimal("200"))
    late_fee: Mapped[Decimal] = mapped_column(Money, default=Decimal("500"))
    tax_rate_pct: Mapped[Decimal] = mapped_column(Rate, default=Decimal("18"))
    due_days: Mapped[int] = mapped_column(default=20)


class Card(TenantEntity, Base):
    """Never holds a PAN, CVV, PIN or track data: only the last four digits."""

    __tablename__ = "cards"
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("card_products.id"))
    last4: Mapped[str] = mapped_column(String(4))
    expiry: Mapped[date] = mapped_column(Date)
    credit_limit: Mapped[Decimal] = mapped_column(Money)
    balance: Mapped[Decimal] = mapped_column(Money, default=ZERO)
    statement_day: Mapped[int] = mapped_column()
    opened_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="issued")
    version: Mapped[int] = mapped_column(default=1)
    product: Mapped[CardProduct] = relationship(lazy="joined")
    __mapper_args__ = {"version_id_col": version}


class CardTransaction(TenantEntity, Base):
    __tablename__ = "card_transactions"
    __table_args__ = (Index("ix_card_transactions_card_date", "card_id", "txn_date"),)
    card_id: Mapped[str] = mapped_column(ForeignKey("cards.id"), index=True)
    txn_date: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(20))  # purchase|refund|payment|fee|interest|tax|payment_reversal
    amount: Mapped[Decimal] = mapped_column(Money)  # always positive; `kind` gives the direction
    description: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(40), default="other")


class CardStatement(TenantEntity, Base):
    __tablename__ = "card_statements"
    __table_args__ = (UniqueConstraint("card_id", "cycle_end"),)
    card_id: Mapped[str] = mapped_column(ForeignKey("cards.id"), index=True)
    cycle_start: Mapped[date] = mapped_column(Date)
    cycle_end: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    opening_balance: Mapped[Decimal] = mapped_column(Money)
    purchases: Mapped[Decimal] = mapped_column(Money)
    credits: Mapped[Decimal] = mapped_column(Money)
    fees: Mapped[Decimal] = mapped_column(Money)
    interest: Mapped[Decimal] = mapped_column(Money)
    tax: Mapped[Decimal] = mapped_column(Money)
    closing_balance: Mapped[Decimal] = mapped_column(Money)
    minimum_due: Mapped[Decimal] = mapped_column(Money)


class Loan(TenantEntity, Base):
    __tablename__ = "loans"
    __table_args__ = (Index("ix_loans_org_status", "org_id", "status"),)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    loan_type: Mapped[str] = mapped_column(String(30))
    principal: Mapped[Decimal] = mapped_column(Money)
    annual_rate: Mapped[Decimal] = mapped_column(Rate)
    method: Mapped[str] = mapped_column(String(10), default="reducing")
    tenure_months: Mapped[int] = mapped_column()
    emi: Mapped[Decimal] = mapped_column(Money)
    late_fee: Mapped[Decimal] = mapped_column(Money, default=Decimal("500"))
    grace_days: Mapped[int] = mapped_column(default=3)
    outstanding_principal: Mapped[Decimal] = mapped_column(Money, default=ZERO)
    status: Mapped[str] = mapped_column(String(20), default="applied")
    dti_pct: Mapped[Decimal | None] = mapped_column(Rate)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    decided_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    decision_note: Mapped[str | None] = mapped_column(String(500))
    disbursed_on: Mapped[date | None] = mapped_column(Date)
    closed_on: Mapped[date | None] = mapped_column(Date)
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class Installment(TenantEntity, Base):
    __tablename__ = "repayment_schedule"
    __table_args__ = (UniqueConstraint("loan_id", "number"),)
    loan_id: Mapped[str] = mapped_column(ForeignKey("loans.id"), index=True)
    number: Mapped[int] = mapped_column()
    due_date: Mapped[date] = mapped_column(Date)
    principal_due: Mapped[Decimal] = mapped_column(Money)
    interest_due: Mapped[Decimal] = mapped_column(Money)
    penalty_due: Mapped[Decimal] = mapped_column(Money, default=ZERO)
    principal_paid: Mapped[Decimal] = mapped_column(Money, default=ZERO)
    interest_paid: Mapped[Decimal] = mapped_column(Money, default=ZERO)
    penalty_paid: Mapped[Decimal] = mapped_column(Money, default=ZERO)

    @property
    def outstanding(self) -> Decimal:
        return (self.principal_due - self.principal_paid + self.interest_due - self.interest_paid
                + self.penalty_due - self.penalty_paid)


class Payment(TenantEntity, Base):
    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("org_id", "idempotency_key"),
        Index("ix_payments_org_date", "org_id", "paid_on"),
        # One bank reference per live payment. Reversed payments release theirs.
        Index("ux_payments_recorded_reference", "org_id", "method", "reference", unique=True,
              sqlite_where=text("status = 'recorded'"), postgresql_where=text("status = 'recorded'")),
    )
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    loan_id: Mapped[str | None] = mapped_column(ForeignKey("loans.id"), index=True)
    card_id: Mapped[str | None] = mapped_column(ForeignKey("cards.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # installment|prepayment|foreclosure|card
    method: Mapped[str] = mapped_column(String(20))
    reference: Mapped[str] = mapped_column(String(80))
    amount: Mapped[Decimal] = mapped_column(Money)
    paid_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="recorded")
    idempotency_key: Mapped[str] = mapped_column(String(80))
    request_hash: Mapped[str] = mapped_column(String(64))
    journal_entry_id: Mapped[str] = mapped_column(ForeignKey("journal_entries.id"))
    recorded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    allocations: Mapped[list["PaymentAllocation"]] = relationship(lazy="selectin")


class PaymentAllocation(TenantEntity, Base):
    __tablename__ = "payment_allocations"
    payment_id: Mapped[str] = mapped_column(ForeignKey("payments.id"), index=True)
    installment_id: Mapped[str | None] = mapped_column(ForeignKey("repayment_schedule.id"))
    component: Mapped[str] = mapped_column(String(20))  # principal|interest|penalty
    amount: Mapped[Decimal] = mapped_column(Money)


class JournalEntry(TenantEntity, Base):
    __tablename__ = "journal_entries"
    __table_args__ = (UniqueConstraint("reverses_id"),)
    entry_date: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(30))
    source_id: Mapped[str] = mapped_column(String(36), index=True)
    reverses_id: Mapped[str | None] = mapped_column(ForeignKey("journal_entries.id"))
    lines: Mapped[list["JournalLine"]] = relationship(lazy="selectin")


class JournalLine(TenantEntity, Base):
    __tablename__ = "journal_lines"
    entry_id: Mapped[str] = mapped_column(ForeignKey("journal_entries.id"), index=True)
    account: Mapped[str] = mapped_column(String(40), index=True)
    debit: Mapped[Decimal] = mapped_column(Money, default=ZERO)
    credit: Mapped[Decimal] = mapped_column(Money, default=ZERO)


class AuditLog(TenantEntity, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_org_created", "org_id", "created_at"),)
    actor_id: Mapped[str] = mapped_column(String(36))
    actor_email: Mapped[str] = mapped_column(String(254))
    action: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(36))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)


IMMUTABLE = (JournalEntry, JournalLine, AuditLog)


def _refuse(mapper, connection, target):
    raise RuntimeError(f"{type(target).__name__} is append-only; post a reversal instead")


for _model in IMMUTABLE:
    event.listen(_model, "before_update", _refuse)
    event.listen(_model, "before_delete", _refuse)


class LinkedCard(TenantEntity, Base):
    """A card a user tracks for themselves, at any bank. Only the last four digits are held."""

    __tablename__ = "linked_cards"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    country: Mapped[str] = mapped_column(String(2))
    bank_name: Mapped[str] = mapped_column(String(120))
    bank_scope: Mapped[str] = mapped_column(String(8))
    nickname: Mapped[str] = mapped_column(String(60))
    network: Mapped[str] = mapped_column(String(20))
    last4: Mapped[str] = mapped_column(String(4))
    currency: Mapped[str] = mapped_column(String(3))
    credit_limit: Mapped[Decimal | None] = mapped_column(Money)


class StatementDocument(TenantEntity, Base):
    """What was read from an uploaded statement. The file itself is not stored."""

    __tablename__ = "statement_documents"
    __table_args__ = (UniqueConstraint("card_id", "sha256"),)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    card_id: Mapped[str] = mapped_column(ForeignKey("linked_cards.id"), index=True)
    filename: Mapped[str] = mapped_column(String(150))
    sha256: Mapped[str] = mapped_column(String(64))
    file_type: Mapped[str] = mapped_column(String(3))
    size: Mapped[int]
    period_start: Mapped[str] = mapped_column(String(10))
    period_end: Mapped[str] = mapped_column(String(10))
    statement_limit: Mapped[Decimal | None] = mapped_column(Money)
    transactions: Mapped[list] = mapped_column(JSON)
