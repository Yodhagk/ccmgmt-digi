"""A user's own cards from any bank, and the statements uploaded against them.

Everything here is private to the signed-in user, staff included: each query filters on their id.
These records never touch the lending ledger.
"""
from __future__ import annotations

import hashlib
from decimal import Decimal
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .. import schemas as s
from ..core.db import get_db
from ..core.errors import DomainError, NotFound
from ..core.security import Principal, audit, current_principal
from ..models import CurrencyRule, LinkedCard, StatementDocument
from ..modules import statements
from ..modules.banks import COUNTRIES
from ..serializers import dump, to_json

router = APIRouter(tags=["my cards"])
MAX_CARDS, MAX_DOCUMENTS = 50, 60


async def read_upload(request: Request) -> bytes:
    """The raw request body, refused as soon as it passes the limit."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > statements.MAX_BYTES:
            raise DomainError("Statements are limited to 5 MB", 413)
    return bytes(body)


def _card(db: Session, p: Principal, card_id: str) -> LinkedCard:
    card = db.scalar(select(LinkedCard).where(LinkedCard.id == card_id, LinkedCard.user_id == p.user.id,
                                              LinkedCard.org_id == p.org_id))
    if card is None:
        raise NotFound("Card")
    return card


def _documents(db: Session, card: LinkedCard) -> list[StatementDocument]:
    return list(db.scalars(select(StatementDocument).where(StatementDocument.card_id == card.id)
                           .order_by(StatementDocument.created_at.desc())))


def _card_view(card: LinkedCard, locale: str) -> dict:
    return {**dump(card), "country_name": COUNTRIES[card.country]["name"], "locale": locale}


def _locales(db: Session) -> dict[str, str]:
    return dict(db.execute(select(CurrencyRule.code, CurrencyRule.locale)).all())


@router.get("/banks")
def list_banks(p: Principal = Depends(current_principal)):
    return [{"code": code, **country} for code, country in
            sorted(COUNTRIES.items(), key=lambda item: item[1]["name"])]


@router.get("/wallet/cards")
def list_cards(p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    locales = _locales(db)
    cards = db.scalars(select(LinkedCard).where(LinkedCard.user_id == p.user.id, LinkedCard.org_id == p.org_id)
                       .order_by(LinkedCard.created_at))
    return [_card_view(c, locales.get(c.currency, "en")) for c in cards]


@router.post("/wallet/cards", status_code=201)
def add_card(body: s.LinkedCardCreate, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    country = COUNTRIES.get(body.country)
    if country is None:
        raise DomainError("Choose a supported country", 422)
    scope = next((kind for kind in ("global", "local") if body.bank_name in country[kind]), "custom")
    currency = body.currency or country["currency"]
    if not db.get(CurrencyRule, currency) and currency != country["currency"]:
        raise DomainError("Choose a supported currency", 422)
    held = db.scalar(select(func.count()).select_from(LinkedCard).where(LinkedCard.user_id == p.user.id))
    if held >= MAX_CARDS:
        raise DomainError(f"You can keep up to {MAX_CARDS} cards", 409)
    card = LinkedCard(org_id=p.org_id, user_id=p.user.id, bank_scope=scope,
                      **body.model_dump(exclude={"currency"}), currency=currency)
    db.add(card)
    db.flush()
    audit(db, p, "wallet.card_added", card)
    db.commit()
    return _card_view(card, _locales(db).get(currency, "en"))


@router.get("/wallet/cards/{card_id}")
def get_card(card_id: str, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    card = _card(db, p, card_id)
    documents = _documents(db, card)
    analysis = statements.analyse(statements.combine([d.transactions for d in documents]))
    # The limit printed on the newest statement is preferred over the one typed in.
    stated = max((d for d in documents if d.statement_limit is not None),
                 key=lambda d: d.period_end, default=None)
    limit = stated.statement_limit if stated else card.credit_limit
    return to_json({
        **_card_view(card, _locales(db).get(card.currency, "en")),
        "documents": [{k: v for k, v in dump(d).items() if k not in {"transactions", "user_id", "sha256"}}
                      for d in documents],
        "analysis": {**analysis, "credit_limit": limit,
                     "credit_limit_source": "statement" if stated else "entered" if limit else None},
    })


@router.post("/wallet/cards/{card_id}/documents", status_code=201)
def upload_statement(card_id: str, content: bytes = Depends(read_upload),
                     filename: str = Query(min_length=1, max_length=150),
                     x_statement_password: str = Header("", max_length=300),
                     p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    card = _card(db, p, card_id)
    digest = hashlib.sha256(content).hexdigest()
    existing = _documents(db, card)
    if any(d.sha256 == digest for d in existing):
        raise DomainError("This statement is already uploaded for this card", 409)
    if len(existing) >= MAX_DOCUMENTS:
        raise DomainError(f"Keep up to {MAX_DOCUMENTS} statements per card; delete an old one first", 409)
    result = statements.read(content, unquote(x_statement_password), month_first=card.country == "US")
    rows = result["transactions"]
    name = statements.mask(filename.replace("\\", "/").rsplit("/", 1)[-1])
    document = StatementDocument(
        org_id=p.org_id, user_id=p.user.id, card_id=card.id, filename=name, sha256=digest,
        file_type=result["file_type"], size=len(content), period_start=rows[0]["date"], period_end=rows[-1]["date"],
        statement_limit=Decimal(result["credit_limit"]) if result["credit_limit"] else None, transactions=rows)
    db.add(document)
    db.flush()
    audit(db, p, "wallet.statement_uploaded", document)
    db.commit()
    return {"id": document.id, "transaction_count": len(rows)}


@router.post("/wallet/documents/{document_id}/delete", status_code=204)
def delete_statement(document_id: str, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    document = db.scalar(select(StatementDocument).where(StatementDocument.id == document_id,
                                                         StatementDocument.user_id == p.user.id,
                                                         StatementDocument.org_id == p.org_id))
    if document is None:
        raise NotFound("Statement")
    audit(db, p, "wallet.statement_deleted", document)
    db.delete(document)
    db.commit()


@router.post("/wallet/cards/{card_id}/delete", status_code=204)
def delete_card(card_id: str, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    card = _card(db, p, card_id)
    audit(db, p, "wallet.card_deleted", card)
    db.execute(delete(StatementDocument).where(StatementDocument.card_id == card.id))
    db.delete(card)
    db.commit()
