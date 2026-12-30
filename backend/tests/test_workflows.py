from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from app.finance import engine
from app.models import AuditLog, JournalLine

from .conftest import PASSWORD, make_loan, make_org


def balances(org):
    rows = org["admin"].get("/ledger/trial-balance")
    assert sum(D(r["debit"]) for r in rows) == sum(D(r["credit"]) for r in rows), "ledger out of balance"
    return {r["account"]: D(r["balance"]) for r in rows}


def today():
    return date.today()


# ---------- security ----------
def test_requires_sign_in_and_rate_limits(client, org):
    assert client.get("/api/v1/loans").status_code == 401
    bad = {"email": "admin@acme.example", "password": "wrong-password"}
    codes = [client.post("/api/v1/auth/login", json=bad).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_cookie_writes_need_csrf_header_and_logout_revokes(client, org):
    client.post("/api/v1/auth/login", json={"email": "admin@acme.example", "password": PASSWORD})
    body = {"full_name": "New Person", "email": "n@acme.example"}
    assert client.post("/api/v1/customers", json=body).status_code == 403
    assert client.post("/api/v1/customers", json=body, headers={"X-Requested-With": "finedge"}).status_code == 201
    client.cookies.clear()
    org["reader"].post("/auth/logout")
    org["reader"].get("/loans", expect=401)


def test_tenants_cannot_see_or_touch_each_other(client, org):
    loan = make_loan(org)
    other = make_org(client, "rival")
    assert other.get("/loans") == [] and other.get("/customers") == []
    other.get(f"/loans/{loan['id']}", expect=404)
    other.pay(f"/loans/{loan['id']}/payments", loan["emi"], today(), expect=404)
    other.post("/loans", {"customer_id": org["customer_id"], "loan_type": "home", "principal": "1000",
                          "annual_rate": "9", "tenure_months": 12}, expect=404)


def test_role_limits(org):
    make_loan(org)
    org["reader"].post("/customers", {"full_name": "No Way", "email": "x@acme.example"}, expect=403)
    org["customer"].get("/users", expect=403)
    org["customer"].get("/ledger/trial-balance", expect=403)
    stranger = org["admin"].post("/customers", {"full_name": "Other Person", "email": "o@acme.example"})
    org["customer"].post("/loans", {"customer_id": stranger["id"], "loan_type": "home", "principal": "1000",
                                    "annual_rate": "9", "tenure_months": 12}, expect=403)
    assert [c["id"] for c in org["customer"].get("/customers")] == [org["customer_id"]]


# ---------- loans ----------
def test_maker_checker_and_kyc_gate(org):
    admin = org["admin"]
    loan = admin.post("/loans", {"customer_id": org["customer_id"], "loan_type": "personal", "principal": "50000",
                                 "annual_rate": "12", "tenure_months": 12})
    admin.post(f"/loans/{loan['id']}/decision", {"approve": True, "note": "self"}, expect=403)
    admin.post(f"/customers/{org['customer_id']}/kyc", {"status": "pending"})
    org["analyst"].post(f"/loans/{loan['id']}/decision", {"approve": True, "note": "no kyc"}, expect=422)
    org["finance"].post(f"/loans/{loan['id']}/disburse", {"disbursed_on": str(today())}, expect=409)


def test_payment_allocation_idempotency_and_reversal(org):
    loan = make_loan(org, months_ago=1)
    path = f"/loans/{loan['id']}/payments"
    finance = org["finance"]
    paid = finance.pay(path, loan["emi"], today(), key="key-000001", reference="UTR1")
    replay = finance.pay(path, loan["emi"], today(), key="key-000001", reference="UTR1")
    assert replay["id"] == paid["id"] and len(finance.get("/payments")) == 1
    finance.pay(path, "1", today(), key="key-000001", reference="UTR1", expect=409)
    finance.pay(path, loan["emi"], today(), reference="UTR1", expect=409)

    first = org["admin"].get(f"/loans/{loan['id']}")["schedule"][0]
    assert D(first["outstanding"]) == 0 and first["interest_paid"] == "1200.00"
    book = balances(org)
    assert book["interest_income"] == D("-1200.00")
    assert book["loan_receivable"] == D(org["admin"].get(f"/loans/{loan['id']}")["outstanding_principal"])

    finance.post(f"/payments/{paid['id']}/reverse", {"reason": "bounced"})
    after = org["admin"].get(f"/loans/{loan['id']}")
    assert after["outstanding_principal"] == "120000.00"
    assert balances(org)["interest_income"] == 0
    finance.post(f"/payments/{paid['id']}/reverse", {"reason": "again"}, expect=409)


def test_partial_payment_late_fee_and_overpayment(org):
    loan = make_loan(org, months_ago=3)
    path = f"/loans/{loan['id']}/payments"
    overdue = org["admin"].get(f"/loans/{loan['id']}")["schedule"][0]
    assert overdue["penalty_due"] == "500.00"
    org["finance"].pay(path, "600", today())
    row = org["admin"].get(f"/loans/{loan['id']}")["schedule"][0]
    assert (row["penalty_paid"], row["interest_paid"], row["principal_paid"]) == ("500.00", "100.00", "0.00")
    org["finance"].pay(path, "999999", today(), expect=422)
    org["finance"].pay(path, loan["emi"], today() + timedelta(days=1), expect=422)
    org["finance"].pay(path, loan["emi"], today() - timedelta(days=1), expect=409)


@pytest.mark.parametrize("option", ["reduce_tenure", "reduce_emi"])
def test_prepayment_rebuilds_schedule(org, option):
    loan = make_loan(org, months_ago=0, tenure=24)
    org["finance"].pay(f"/loans/{loan['id']}/payments", "60000", today(), kind="prepayment", prepay_option=option)
    after = org["admin"].get(f"/loans/{loan['id']}")
    assert after["outstanding_principal"] == "60000.00"
    assert sum(D(r["principal_due"]) for r in after["schedule"]) == D("60000.00")
    if option == "reduce_tenure":
        assert len(after["schedule"]) < 24 and after["emi"] == loan["emi"]
    else:
        assert len(after["schedule"]) == 24 and D(after["emi"]) < D(loan["emi"])
    balances(org)


@pytest.mark.parametrize("method", ["reducing", "flat"])
def test_foreclosure_closes_loan_and_clears_receivable(org, method):
    loan = make_loan(org, months_ago=2, method=method)
    quote = org["finance"].get(f"/loans/{loan['id']}/foreclosure-quote")
    path = f"/loans/{loan['id']}/payments"
    org["finance"].pay(path, D(quote["total"]) - 1, today(), kind="foreclosure", expect=422)
    org["finance"].pay(path, quote["total"], today(), kind="foreclosure")
    after = org["admin"].get(f"/loans/{loan['id']}")
    assert after["status"] == "closed" and all(D(r["outstanding"]) == 0 for r in after["schedule"])
    assert balances(org)["loan_receivable"] == 0
    org["finance"].pay(path, "100", today(), expect=409)


# ---------- cards ----------
def make_card(org, opened):
    admin = org["admin"]
    product = admin.post("/card-products", {"name": "Gold", "issuer_name": "Sandbox", "apr": "36"})
    card = admin.post("/cards", {"customer_id": org["customer_id"], "product_id": product["id"], "last4": "1111",
                                 "expiry": str(engine.add_months(today(), 24)), "credit_limit": "50000",
                                 "statement_day": 10, "opened_on": str(opened)})
    admin.post(f"/cards/{card['id']}/status", {"status": "active"})
    return card["id"]


def spend(org, card_id, amount, on, expect=None):
    return org["admin"].post(f"/cards/{card_id}/transactions",
                             {"txn_date": str(on), "amount": amount, "description": "Shop"}, expect=expect)


def test_card_limit_freeze_and_ownership(org):
    card_id = make_card(org, today() - timedelta(days=5))
    spend(org, card_id, "60000", today(), expect=422)
    org["customer"].post(f"/cards/{card_id}/status", {"status": "frozen"})
    spend(org, card_id, "100", today(), expect=409)
    org["customer"].post(f"/cards/{card_id}/status", {"status": "closed"}, expect=403)
    org["customer"].post(f"/cards/{card_id}/transactions",
                         {"txn_date": str(today()), "amount": "1", "description": "x"}, expect=403)


def test_billing_charges_interest_and_late_fee_when_unpaid(org):
    opened = engine.add_months(today(), -4).replace(day=1)
    card_id = make_card(org, opened)
    spend(org, card_id, "10000", opened)
    admin = org["admin"]
    first = admin.post(f"/cards/{card_id}/statements")
    assert first["interest"] == "0.00" and first["closing_balance"] == "10000.00"
    assert first["minimum_due"] == "500.00"
    second = admin.post(f"/cards/{card_id}/statements")
    cycle_days = (date.fromisoformat(second["cycle_end"]) - date.fromisoformat(second["cycle_start"])).days + 1
    assert D(second["interest"]) == engine.money(D("10000") * cycle_days * D("36") / 100 / 365)
    assert second["fees"] == "500.00"
    assert D(second["tax"]) == engine.money((D(second["interest"]) + 500) * D("0.18"))
    spend(org, card_id, "5", opened, expect=422)
    assert balances(org)["card_receivable"] == D(second["closing_balance"])


def test_paying_in_full_keeps_grace_and_reversal_restores_balance(org):
    opened = engine.add_months(today(), -4).replace(day=1)
    card_id = make_card(org, opened)
    spend(org, card_id, "10000", opened)
    admin = org["admin"]
    first = admin.post(f"/cards/{card_id}/statements")
    paid_on = date.fromisoformat(first["cycle_end"]) + timedelta(days=5)
    payment = org["finance"].pay(f"/cards/{card_id}/payments", "10000", paid_on)
    second = admin.post(f"/cards/{card_id}/statements")
    assert (second["interest"], second["fees"], second["closing_balance"]) == ("0.00", "0.00", "0.00")
    csv = admin.get(f"/statements/{second['id']}/csv")
    assert "payment" in csv and "10000.00" in csv and ",INR" in csv
    org["finance"].post(f"/payments/{payment['id']}/reverse", {"reason": "cheque bounced"})
    assert admin.get(f"/cards/{card_id}")["balance"] == "10000.00"
    assert balances(org)["card_receivable"] == D("10000.00")


# ---------- ledger & debt ----------
def test_ledger_and_audit_rows_are_append_only(client, org):
    make_loan(org)
    for model in (JournalLine, AuditLog):
        with client.session_factory() as session:
            session.delete(session.query(model).first())
            with pytest.raises(RuntimeError):
                session.commit()


def test_dashboard_and_debt_plan_use_the_customers_own_data(org):
    loan = make_loan(org, months_ago=2)
    board = org["customer"].get("/dashboard")
    assert board["total_outstanding"] == loan["outstanding_principal"]
    assert D(board["overdue"]) > 0 and board["upcoming"][0]["id"] == loan["id"]
    plan = org["customer"].post("/debt/plan", {"extra_monthly": "5000"})
    by_name = {p["strategy"]: p for p in plan["plans"]}
    assert by_name["avalanche"]["months"] < by_name["minimum"]["months"]


def test_on_time_payment_entered_late_carries_no_late_fee(org):
    loan = make_loan(org, months_ago=2)  # viewing it has already assessed the fee
    due = loan["schedule"][0]["due_date"]
    assert loan["schedule"][0]["penalty_due"] == "500.00"
    org["finance"].pay(f"/loans/{loan['id']}/payments", loan["emi"], due)
    row = org["admin"].get(f"/loans/{loan['id']}")["schedule"][0]
    assert (row["penalty_due"], row["outstanding"]) == ("0.00", "0.00")


def test_a_reversed_payments_reference_can_be_recorded_again(org):
    loan = make_loan(org, months_ago=1)
    path = f"/loans/{loan['id']}/payments"
    first = org["finance"].pay(path, "100", today(), reference="UTR-REUSE")
    org["finance"].post(f"/payments/{first['id']}/reverse", {"reason": "wrong account"})
    org["finance"].pay(path, "100", today(), reference="UTR-REUSE")
