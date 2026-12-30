"""Two requests that both pass the in-code checks before either has committed."""
from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.core.db import Base, make_engine
from app.core.errors import DomainError
from app.core.rbac import permissions_for
from app.core.security import Principal
from app.finance import engine
from app.models import Customer, JournalEntry, Loan, Organization, Payment, User
from app.modules import loans, payments


@pytest.fixture
def bank(tmp_path):
    database = make_engine(f"sqlite:///{tmp_path / 'race.db'}")
    Base.metadata.create_all(database)
    factory = sessionmaker(database, expire_on_commit=False)
    with factory() as db:
        org = Organization(name="o")
        db.add(org)
        db.flush()
        user = User(org_id=org.id, email="f@x.example", full_name="F", password_hash="-", role="org_admin")
        customer = Customer(org_id=org.id, full_name="C", email="c@x.example")
        db.add_all([user, customer])
        db.flush()
        who = Principal(user, None, permissions_for("org_admin"))
        ids = []
        for _ in range(2):
            loan = Loan(org_id=org.id, customer_id=customer.id, loan_type="personal", principal=D("12000"),
                        annual_rate=D("12"), tenure_months=12, emi=D("1066.19"), status="approved",
                        created_by=user.id)
            db.add(loan)
            db.flush()
            loans.disburse(db, who, loan, engine.add_months(date.today(), -1), None)
            ids.append(loan.id)
        db.commit()
    yield factory, who, ids
    database.dispose()


def data(reference, amount="50"):
    return {"amount": D(amount), "paid_on": date.today(), "method": "upi", "reference": reference,
            "kind": "installment"}


def race(monkeypatch, bank, first, second):
    """Commit `first` after `second` has passed its checks but before it writes. Each is (loan, data, key)."""
    factory, who, _ = bank
    real, won = loans.assess_late_fees, []

    def compete(db, loan, as_of, rows=None):
        if not won:
            won.append(None)
            with factory() as other:
                won[0] = payments.record_and_commit(other, who, other.get(Loan, first[0]), first[1], first[2]).id
        real(db, loan, as_of, rows)

    monkeypatch.setattr(loans, "assess_late_fees", compete)
    with factory() as db:
        result = payments.record_and_commit(db, who, db.get(Loan, second[0]), second[1], second[2])
    return won[0], result


def counts(factory):
    with factory() as db:
        return (db.scalar(select(func.count()).select_from(Payment)),
                db.scalar(select(func.count()).select_from(JournalEntry).where(
                    JournalEntry.description.startswith("Payment"))))


def test_simultaneous_retry_returns_the_original_payment(monkeypatch, bank):
    factory, _, (loan, _other) = bank
    request = (loan, data("UTR-1"), "key-aaaaaaaa")
    original, replayed = race(monkeypatch, bank, request, request)
    assert replayed.id == original
    assert counts(factory) == (1, 1)


def test_same_key_for_different_data_is_refused_when_simultaneous(monkeypatch, bank):
    factory, _, (loan, _other) = bank
    with pytest.raises(DomainError, match="Idempotency key"):
        race(monkeypatch, bank, (loan, data("UTR-1"), "key-aaaaaaaa"), (loan, data("UTR-2"), "key-aaaaaaaa"))
    assert counts(factory) == (1, 1)


def test_two_accounts_cannot_claim_one_bank_reference(monkeypatch, bank):
    factory, _, (one, two) = bank
    with pytest.raises(DomainError, match="already recorded"):
        race(monkeypatch, bank, (one, data("UTR-9"), "key-aaaaaaaa"), (two, data("UTR-9"), "key-bbbbbbbb"))
    assert counts(factory) == (1, 1)
