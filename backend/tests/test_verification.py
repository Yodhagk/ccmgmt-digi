from app.modules import verification
from .conftest import PASSWORD

data = dict(account_type="individual", full_name="Demo Person", email="demo@example.com",
            currency="USD", password=PASSWORD)


def test_gate_and_replay(client):
    invalid = client.post("/api/v1/auth/register", json={**data, "currency": "XYZ"})
    assert invalid.status_code == 422 and PASSWORD not in invalid.text
    result = client.post("/api/v1/auth/register", json=data).json()
    assert set(result) == {"challenge"}
    assert client.post("/api/v1/auth/login", json={"email": data["email"], "password": PASSWORD}).json() == result
    assert client.get("/api/v1/dashboard").status_code == 401
    assert client.post("/api/v1/auth/resend", json=result).status_code == 429
    payload = {**result, "code": client.mailbox[result["challenge"]]}
    verified = client.post("/api/v1/auth/verify", json=payload, headers={"X-Requested-With": "finedge"})
    assert verified.json() == {"authenticated": True}
    assert client.get("/api/v1/dashboard").status_code == 200
    assert client.get("/api/v1/auth/me").json()["currency"] == "USD"
    assert client.post("/api/v1/auth/verify", json=payload).status_code == 400


def test_limits_rotation_expiry(client, monkeypatch):
    class Clock:
        value = 10000

        @staticmethod
        def time():
            return Clock.value
    monkeypatch.setattr(verification, "time", Clock)
    ticket = client.post("/api/v1/auth/register", json=data).json()
    code = client.mailbox[ticket["challenge"]]
    wrong = "000000" if code != "000000" else "111111"
    for attempt in [wrong] * 5 + [code]:
        assert client.post("/api/v1/auth/verify", json={**ticket, "code": attempt}).status_code == 400
    Clock.value += 61
    new = client.post("/api/v1/auth/resend", json=ticket).json()
    assert new != ticket
    assert client.post("/api/v1/auth/verify", json={**ticket, "code": code}).status_code == 400
    Clock.value += 601
    payload = {**new, "code": client.mailbox[new["challenge"]]}
    assert client.post("/api/v1/auth/verify", json=payload).status_code == 400


def test_delivery_failure_rolls_back(client, monkeypatch):
    from app.core.errors import DomainError

    def fail(*args):
        raise DomainError("Delivery failed", 503)
    with monkeypatch.context() as m:
        m.setattr(verification, "deliver", fail)
        assert client.post("/api/v1/auth/register", json=data).status_code == 503
    assert client.post("/api/v1/auth/register", json=data).status_code == 201
