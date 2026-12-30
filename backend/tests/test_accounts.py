from .conftest import PASSWORD, make_org, verified


def test_personal_account(client):
    data = dict(account_type="individual", full_name="Test Member", email="member@example.com", password=PASSWORD)
    assert client.post("/api/v1/auth/register", json={**data, "employee_id": "77"}).status_code == 422
    response = client.post("/api/v1/auth/register", json=data)
    assert response.status_code == 201
    personal = verified(client, response)
    me = personal.get("/auth/me")
    assert me["account_type"] == "individual" and me["employee_id"] is None
    assert [row["id"] for row in personal.get("/customers")] == [me["customer_id"]]
    personal.get("/users", expect=403)
    personal.get("/dashboard")


def test_employee_scope(client):
    owner = make_org(client)
    other = make_org(client, "second")
    assert owner.get("/auth/me")["employee_id"].startswith("EMP-")
    data = dict(full_name="Alex Test", email="alex@example.com", password=PASSWORD,
                role="read_only", employee_id="ops-7")
    assert owner.post("/users", data)["employee_id"] == "OPS-7"
    data.update(email="other@example.com", employee_id="OPS-7")
    owner.post("/users", data, expect=409)
    other.post("/users", data)
    assert all(u["email"] != data["email"] for u in owner.get("/users"))
