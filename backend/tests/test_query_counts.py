"""List and summary endpoints must not issue more queries as accounts are added."""
from datetime import date, timedelta

from sqlalchemy import event

from app.finance import engine

from .conftest import make_loan


def queries(client, api, path):
    statements = []
    database = client.session_factory.kw["bind"]

    def listener(*args):
        statements.append(1)

    event.listen(database, "before_cursor_execute", listener)
    try:
        api.get(path)
    finally:
        event.remove(database, "before_cursor_execute", listener)
    return len(statements)


def test_query_count_is_independent_of_account_count(client, org):
    admin = org["admin"]
    product = admin.post("/card-products", {"name": "Gold", "issuer_name": "Sandbox", "apr": "36"})

    def add_account():
        opened = date.today() - timedelta(days=45)
        card = admin.post("/cards", {
            "customer_id": org["customer_id"], "product_id": product["id"], "last4": "1111",
            "expiry": str(engine.add_months(date.today(), 24)), "credit_limit": "50000",
            "statement_day": opened.day if opened.day <= 28 else 28, "opened_on": str(opened)})
        admin.post(f"/cards/{card['id']}/statements")
        make_loan(org, months_ago=0)

    paths = ("/dashboard", "/cards", "/loans", "/transactions")
    add_account()
    before = {p: queries(client, admin, p) for p in paths}
    add_account()
    add_account()
    assert {p: queries(client, admin, p) for p in paths} == before
