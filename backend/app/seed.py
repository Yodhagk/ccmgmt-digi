"""Synthetic demo data, created through the real business services so the ledger balances.

Run after migrations:  python -m app.seed
"""
from datetime import date, timedelta
from decimal import Decimal as D

from sqlalchemy import select

from .core.config import get_settings
from .core.db import SessionLocal
from .core.rbac import permissions_for
from .core.security import Principal, hash_password
from .finance import engine
from .models import Card, CardProduct, Customer, Organization, User
from .modules import cards, loans, payments

PASSWORD = "Demo@Passw0rd"
STAFF = {"admin": "org_admin", "officer": "loan_officer", "analyst": "credit_analyst",
         "finance": "finance_manager", "auditor": "auditor", "customer": "customer"}


def run() -> None:
    if not get_settings().is_dev:
        raise SystemExit("Refusing to seed demo accounts outside development")
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.email == "admin@demo.finedge.example")):
            print("Demo data already present")
            return
        org = Organization(name="Demo Finance Co (synthetic)")
        db.add(org)
        db.flush()
        users = {}
        for handle, role in STAFF.items():
            user = User(email_verified=True, org_id=org.id, email=f"{handle}@demo.finedge.example", full_name=f"Demo {handle.title()}",
                        role=role, password_hash=hash_password(PASSWORD))
            if role != "customer":
                user.employee_id = "DEMO-" + handle.upper()
            db.add(user)
            users[handle] = user
        db.flush()
        who = {h: Principal(u, None, permissions_for(u.role)) for h, u in users.items()}

        customer = Customer(org_id=org.id, user_id=users["customer"].id, full_name="Demo Customer",
                            email=users["customer"].email, monthly_income=D("150000"),
                            monthly_expenses=D("60000"), kyc_status="verified")
        product = CardProduct(org_id=org.id, name="Demo Platinum", issuer_name="Sandbox Bank", apr=D("42"))
        db.add_all([customer, product])
        db.flush()

        today = date.today()
        opened = engine.add_months(today, -3).replace(day=1)
        card = Card(org_id=org.id, customer_id=customer.id, product_id=product.id, last4="4242",
                    expiry=engine.add_months(today, 36), credit_limit=D("200000"), statement_day=15,
                    opened_on=opened, status="active")
        card.product = product
        db.add(card)
        db.flush()
        spends = [("18500", "travel", "Flight tickets"), ("4200", "dining", "Restaurant"),
                  ("9650", "groceries", "Supermarket"), ("12999", "shopping", "Electronics store"),
                  ("3100", "utilities", "Electricity bill")]
        cycle = 0
        while True:
            start, end = cards.next_cycle(db, card)
            last_day = min(end, today)
            for offset in range(3):
                amount, category, label = spends[(cycle + offset) % len(spends)]
                on = min(start + timedelta(days=3 + offset * 6), last_day)
                cards.record_transaction(db, card, on, "purchase", D(amount), label, category)
            if end >= today:
                break
            statement = cards.generate_statement(db, card)
            cycle += 1
            pay_on = statement.cycle_end + timedelta(days=10)
            if pay_on <= today:
                payments.record(db, who["finance"], card, {
                    "amount": statement.minimum_due * 3, "paid_on": pay_on, "method": "neft",
                    "reference": f"DEMO-CARD-{cycle}"}, f"seed-card-{cycle}")

        def make_loan(kind, amount, rate, months, disbursed, paid):
            loan = loans.apply(db, who["officer"], customer, {
                "loan_type": kind, "principal": D(amount), "annual_rate": D(rate),
                "tenure_months": months, "method": "reducing"})
            loans.decide(db, who["analyst"], loan, True, "Synthetic approval for demo data")
            loans.disburse(db, who["finance"], loan, disbursed, None)
            for number, row in enumerate(loans.schedule(db, loan)[:paid], 1):
                payments.record(db, who["finance"], loan, {
                    "amount": loan.emi, "paid_on": row.due_date, "method": "upi",
                    "reference": f"DEMO-{kind}-{number}", "kind": "installment"}, f"seed-{kind}-{number}")

        make_loan("personal", "300000", "14.5", 36, engine.add_months(today, -7), 6)
        make_loan("vehicle", "800000", "9.25", 60, engine.add_months(today, -4), 3)
        loans.apply(db, who["officer"], customer, {
            "loan_type": "education", "principal": D("500000"), "annual_rate": D("10.5"),
            "tenure_months": 84, "method": "reducing"})
        db.commit()
    print(f"Seeded. Sign in as <{'|'.join(STAFF)}>@demo.finedge.example, password {PASSWORD}")


if __name__ == "__main__":
    run()
