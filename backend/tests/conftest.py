import os
import uuid
from datetime import date

os.environ["FINEDGE_ENV"] = "test"
os.environ["FINEDGE_DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy import create_engine

from app.core import security
from app.core.db import Base, get_db
from app.finance import engine as finance
from app.main import app

PASSWORD = "Str0ng-password"


@pytest.fixture
def client(monkeypatch):
    # Tests build the schema from the models and override get_db, so there are no migrations to check.
    monkeypatch.setattr("app.main.require_current_schema", lambda _: None)
    database = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(database)
    factory = sessionmaker(database, expire_on_commit=False)

    def override():
        with factory() as session:
            yield session

    from app.models import CurrencyRule
    with factory.begin() as db:
        db.add_all([CurrencyRule(code="INR", locale="en-IN"), CurrencyRule(code="USD", locale="en-US")])
    mailbox = {}
    monkeypatch.setattr("app.modules.verification.deliver", lambda email, code, key: mailbox.update({key: code}))
    app.dependency_overrides[get_db] = override
    security._failures.clear()
    with TestClient(app) as test_client:
        test_client.mailbox = mailbox
        test_client.session_factory = factory
        yield test_client
    app.dependency_overrides.clear()
    database.dispose()


class Api:
    """A signed-in user, authenticating with a bearer token."""

    def __init__(self, client, token):
        self.client = client
        self.headers = {"Authorization": f"Bearer {token}"}

    def call(self, method, path, expect=None, headers=None, **kwargs):
        response = self.client.request(method, f"/api/v1{path}", headers={**self.headers, **(headers or {})}, **kwargs)
        if expect is None:
            assert response.status_code < 300, response.text
        else:
            assert response.status_code == expect, response.text
        is_json = response.content and "json" in response.headers.get("content-type", "")
        return response.json() if is_json else response.text

    def get(self, path, **kwargs):
        return self.call("GET", path, **kwargs)

    def post(self, path, body=None, **kwargs):
        return self.call("POST", path, json=body or {}, **kwargs)

    def pay(self, path, amount, paid_on, expect=None, key=None, reference=None, **extra):
        key = key or str(uuid.uuid4())
        body = {"amount": str(amount), "paid_on": str(paid_on), "method": "upi", "reference": reference or key[:20],
                **extra}
        return self.post(path, body, expect=expect, headers={"Idempotency-Key": key})


def verified(client, response):
    if "challenge" in response.json():
        key = response.json()["challenge"]
        response = client.post("/api/v1/auth/verify", json={"challenge": key, "code": client.mailbox[key]})
    client.cookies.clear()
    return Api(client, response.json()["access_token"])


def sign_in(client, email):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    return verified(client, response)


def make_org(client, slug="acme"):
    response = client.post("/api/v1/auth/register", json={
        "organization_name": slug, "full_name": "Admin User", "email": f"admin@{slug}.example",
        "password": PASSWORD})
    assert response.status_code == 201, response.text
    return verified(client, response)


@pytest.fixture
def org(client):
    """An organization with staff in separate roles and a KYC-verified customer."""
    admin = make_org(client)
    roles = {"officer": "loan_officer", "analyst": "credit_analyst", "finance": "finance_manager",
             "reader": "read_only"}
    staff = {}
    for name, role in roles.items():
        admin.post("/users", {"full_name": name.title(), "email": f"{name}@acme.example", "password": PASSWORD,
                              "role": role})
        staff[name] = sign_in(client, f"{name}@acme.example")
    customer = admin.post("/customers", {"full_name": "Test Customer", "email": "cust@acme.example",
                                         "monthly_income": "100000", "portal_password": PASSWORD})
    admin.post(f"/customers/{customer['id']}/kyc", {"status": "verified"})
    return {"admin": admin, "customer_id": customer["id"],
            "customer": sign_in(client, "cust@acme.example"), **staff}


def make_loan(org, months_ago=2, principal="120000", rate="12", tenure=12, method="reducing"):
    loan = org["officer"].post("/loans", {
        "customer_id": org["customer_id"], "loan_type": "personal", "principal": principal, "annual_rate": rate,
        "tenure_months": tenure, "method": method})
    org["analyst"].post(f"/loans/{loan['id']}/decision", {"approve": True, "note": "meets policy"})
    on = finance.add_months(date.today(), -months_ago)
    org["finance"].post(f"/loans/{loan['id']}/disburse", {"disbursed_on": str(on)})
    return org["admin"].get(f"/loans/{loan['id']}")
