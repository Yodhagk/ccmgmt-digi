from datetime import date
from decimal import Decimal as D

import pytest
from sqlalchemy.orm import sessionmaker
from sqlalchemy.orm.exc import StaleDataError

from app.core.db import Base, make_engine
from app.core.rbac import permissions_for
from app.core.security import Principal
from app.finance import engine
from app.models import Customer, Installment, Loan, Organization, User
from app.modules import loans, payments


def test_simultaneous_partial_payments_cannot_overwrite_each_other(tmp_path):
    database = make_engine(f"sqlite:///{tmp_path / 'race.db'}")
    Base.metadata.create_all(database)
    factory = sessionmaker(database, expire_on_commit=False, autoflush=False)
    with factory() as db:
        org = Organization(name="o")
        db.add(org)
        db.flush()
        user = User(org_id=org.id, email="f@x.example", full_name="F", password_hash="-", role="org_admin")
        db.add(user)
        db.flush()
        customer = Customer(org_id=org.id, full_name="C", email="c@x.example")
        db.add(customer)
        db.flush()
        loan = Loan(org_id=org.id, customer_id=customer.id, loan_type="personal", principal=D("12000"),
                    annual_rate=D("12"), tenure_months=12, emi=D("1066.19"), status="approved", created_by=user.id)
        db.add(loan)
        db.flush()
        who = Principal(user, None, permissions_for("org_admin"))
        loans.disburse(db, who, loan, engine.add_months(date.today(), -1), None)
        db.commit()
        loan_id = loan.id

    def data(reference):
        return {"amount": D("50"), "paid_on": date.today(), "method": "upi", "reference": reference,
                "kind": "installment"}

    with factory() as first, factory() as second:
        stale = second.get(Loan, loan_id)  # read before the other payment commits
        payments.record(first, who, first.get(Loan, loan_id), data("A-1"), "key-aaaa")
        first.commit()
        with pytest.raises(StaleDataError):
            payments.record(second, who, stale, data("B-1"), "key-bbbb")
            second.commit()
    with factory() as db:
        row = db.query(Installment).filter_by(loan_id=loan_id, number=1).one()
        assert row.interest_paid == D("50.00")
    database.dispose()
