import io

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.core.config import Settings
from app.core.errors import DomainError
from app.modules import statements, verification
from .conftest import make_org

CARD = dict(country="IN", bank_name="HDFC Bank", nickname="Daily", network="visa", last4="4321", credit_limit="100000")
CSV = b"""Statement for card 4111 1111 1111 4321
Total Credit Limit,"2,50,000.00"
Date,Description,Amount
03/01/2026,NETFLIX.COM 8812,649.00
10/01/2026,Big Store,1200.00
15/01/2026,Payment received - thank you,5000.00 CR
20/01/2026,Late payment fee,500.00
20/01/2026,GST on charges,90.00
03/02/2026,NETFLIX.COM 9921,649.00
03/03/2026,NETFLIX.COM 1022,649.00
"""


def upload(user, card_id, content, name="jan.csv", expect=201, **headers):
    return user.call("POST", f"/wallet/cards/{card_id}/documents", expect=expect, params={"filename": name},
                     content=content, headers={"Content-Type": "application/octet-stream", **headers})


def test_cards_from_several_countries_and_statement_analysis(client):
    user = make_org(client)
    directory = {c["code"]: c for c in user.get("/banks")}
    assert "HDFC Bank" in directory["IN"]["local"] and "HSBC" in directory["IN"]["global"]

    card = user.post("/wallet/cards", CARD)
    assert (card["currency"], card["bank_scope"]) == ("INR", "local")
    abroad = user.post("/wallet/cards", {**CARD, "country": "US", "bank_name": "My Credit Union"})
    assert (abroad["currency"], abroad["bank_scope"]) == ("USD", "custom")
    user.post("/wallet/cards", {**CARD, "last4": "4111111111111111"}, expect=422)
    user.post("/wallet/cards", {**CARD, "cvv": "123"}, expect=422)

    upload(user, card["id"], CSV)
    upload(user, card["id"], CSV, expect=409)
    detail = user.get(f"/wallet/cards/{card['id']}")
    assert "4111 1111" not in str(detail)
    found = detail["analysis"]
    assert (found["credit_limit"], found["credit_limit_source"]) == ("250000.00", "statement")
    assert found["total_charges"] == "590.00" and found["total_paid"] == "5000.00"
    assert {c["type"]: c["amount"] for c in found["charges"]} == {"late_fee": "500.00", "tax": "90.00"}
    [regular] = found["regular_payments"]
    assert (regular["typical_amount"], regular["times"]) == ("649.00", 3)

    # An overlapping file adds only what is new.
    upload(user, card["id"], CSV + b"04/03/2026,New Shop,10.00\n", name="feb.csv")
    assert user.get(f"/wallet/cards/{card['id']}")["analysis"]["transaction_count"] == found["transaction_count"] + 1


def test_wallet_is_private_even_from_the_administrator(client, org):
    owner = org["customer"]
    card = owner.post("/wallet/cards", CARD)
    document = upload(owner, card["id"], CSV)
    for other in (org["admin"], make_org(client, "other")):
        assert other.get("/wallet/cards") == []
        other.get(f"/wallet/cards/{card['id']}", expect=404)
        upload(other, card["id"], CSV, expect=404)
        other.post(f"/wallet/documents/{document['id']}/delete", expect=404)
        other.post(f"/wallet/cards/{card['id']}/delete", expect=404)
    owner.post(f"/wallet/cards/{card['id']}/delete", expect=204)
    assert owner.get("/wallet/cards") == []


def test_bad_files_are_refused(client):
    user = make_org(client)
    card = user.post("/wallet/cards", CARD)
    upload(user, card["id"], b"", expect=422)
    upload(user, card["id"], b"\x00\x01binary", expect=422)
    upload(user, card["id"], b"name,value\na,1\n", expect=422)
    upload(user, card["id"], b"%PDF-1.7 broken", expect=422)
    upload(user, card["id"], b"x" * (statements.MAX_BYTES + 1), expect=413)


def pdf(lines, password=None):
    writer = PdfWriter()
    page = writer.add_blank_page(width=600, height=800)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Courier")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject(
        {NameObject("/F1"): writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data("".join(f"BT /F1 10 Tf 40 {760 - 16 * i} Td ({line}) Tj ET\n"
                            for i, line in enumerate(lines)).encode())
    page[NameObject("/Contents")] = writer._add_object(stream)
    if password:
        writer.encrypt(password, algorithm="AES-256")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_pdf_statements_including_password_protected():
    lines = ["Credit Limit: 75,000.00", "05 Jan 2026   Coffee House   250.00",
             "09 Jan 2026   Interest charge   120.50", "12 Jan 2026   Payment   1,000.00 CR"]
    result = statements.read(pdf(lines))
    assert result["credit_limit"] == "75000.00"
    assert [(t["type"], t["amount"]) for t in result["transactions"]] == [
        ("purchase", "250.00"), ("interest", "120.50"), ("payment", "-1000.00")]
    locked = pdf(lines, password="secret")
    assert PdfReader(io.BytesIO(locked)).is_encrypted
    with pytest.raises(DomainError, match="password"):
        statements.read(locked)
    assert len(statements.read(locked, "secret")["transactions"]) == 3


@pytest.mark.parametrize("text,value", [("1,234.56", "1234.56"), ("1.234,56", "1234.56"), ("1,23,456.00", "123456.00"),
                                        ("(45.00)", "-45.00"), ("45.00 CR", "-45.00"), ("1,234", "1234.00")])
def test_amount_formats(text, value):
    assert str(statements.parse_amount(text)) == value


def test_dev_mail_folder_receives_each_users_code(tmp_path, monkeypatch):
    settings = Settings(_env_file=None, env="development", mail_outbox=str(tmp_path))
    monkeypatch.setattr(verification, "get_settings", lambda: settings)
    for email in ("one@example.com", "two@example.com"):
        verification.deliver(email, "123456", "challenge")
    assert sorted(f.name for f in tmp_path.iterdir()) == ["one@example.com.txt", "two@example.com.txt"]
    assert "123456" in (tmp_path / "one@example.com.txt").read_text()


@pytest.mark.parametrize("change", [{"mail_outbox": "x"}, {"smtp_starttls": False}, {"smtp_host": ""}])
def test_uat_and_production_require_real_mail(change):
    good = {"env": "uat", "jwt_secret": "s" * 40, "smtp_host": "mail.internal", "mail_from": "a@example.com"}
    Settings(_env_file=None, **good)
    with pytest.raises(ValueError, match="STARTTLS"):
        Settings(_env_file=None, **{**good, **change})
