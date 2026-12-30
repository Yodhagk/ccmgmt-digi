"""The dashboard loads only some installments; its totals must still match the full schedule."""
from datetime import date
from decimal import Decimal

from .conftest import make_loan


def expected(loan):
    open_rows = [r for r in loan["schedule"] if Decimal(r["outstanding"]) > 0]
    overdue = sum((Decimal(r["outstanding"]) for r in open_rows if r["due_date"] < str(date.today())), Decimal(0))
    return overdue, (open_rows[0]["due_date"], Decimal(open_rows[0]["outstanding"]))


def test_overdue_and_next_payment_match_the_schedule(org):
    loan = make_loan(org, months_ago=4)
    admin = org["admin"]
    for _ in range(2):  # arrears first, then with the oldest installment settled
        dashboard = admin.get("/dashboard")
        overdue, (due_date, amount) = expected(admin.get(f"/loans/{loan['id']}"))
        assert overdue > 0
        assert Decimal(dashboard["overdue"]) == overdue
        [upcoming] = dashboard["upcoming"]
        assert (upcoming["due_date"], Decimal(upcoming["amount"])) == (due_date, amount)
        org["finance"].pay(f"/loans/{loan['id']}/payments", amount, date.today())
