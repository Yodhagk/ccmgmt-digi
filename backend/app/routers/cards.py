from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import schemas as s
from ..core.access import fetch, scoped
from ..core.db import get_db
from ..core.errors import NotFound
from ..core.security import Principal, audit, current_principal, require
from ..models import Card, CardProduct, CardStatement, CardTransaction
from ..modules import cards
from ..serializers import card_view, dump, dump_rows

router = APIRouter()
TRANSACTION_LIMIT = 500


def _view(db: Session, card: Card) -> dict:
    return card_view(card, cards.amount_due(db, card))


@router.get("/card-products", tags=["cards"])
def list_products(p: Principal = Depends(require("cards:read")), db: Session = Depends(get_db)):
    return [dump(x) for x in db.scalars(select(CardProduct).where(CardProduct.org_id == p.org_id))]


@router.post("/card-products", status_code=201, tags=["cards"])
def create_product(body: s.ProductCreate, p: Principal = Depends(require("products:write")),
                   db: Session = Depends(get_db)):
    product = CardProduct(org_id=p.org_id, **body.model_dump())
    db.add(product)
    db.flush()
    audit(db, p, "card_product.created", product)
    db.commit()
    return dump(product)


@router.get("/cards", tags=["cards"])
def list_cards(p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    found = list(db.scalars(scoped(p, Card, "cards:read").order_by(Card.created_at)))
    dues = cards.amounts_due(db, found)
    return [card_view(c, dues.get(c.id)) for c in found]


@router.post("/cards", status_code=201, tags=["cards"])
def issue_card(body: s.CardCreate, p: Principal = Depends(require("cards:write")), db: Session = Depends(get_db)):
    card = cards.issue(db, p, body.model_dump())
    db.commit()
    return _view(db, card)


@router.get("/cards/{card_id}", tags=["cards"])
def get_card(card_id: str, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    card = fetch(db, p, Card, card_id, "cards:read")
    start, end = cards.next_cycle(db, card)
    return {**_view(db, card), "current_cycle": {"start": start, "end": end},
            "transactions": [dump(t) for t in cards.transactions(db, card)],
            "statements": [dump(x) for x in cards.statements(db, card)]}


@router.post("/cards/{card_id}/status", tags=["cards"])
def set_card_status(card_id: str, body: s.CardStatus, p: Principal = Depends(current_principal),
                    db: Session = Depends(get_db)):
    """Updates this system's record only; no issuer network call is made."""
    card = fetch(db, p, Card, card_id, "cards:read")
    cards.change_status(db, p, card, body.status)
    db.commit()
    return _view(db, card)


@router.post("/cards/{card_id}/transactions", status_code=201, tags=["cards"])
def add_transaction(card_id: str, body: s.TransactionCreate, p: Principal = Depends(require("cards:write")),
                    db: Session = Depends(get_db)):
    card = fetch(db, p, Card, card_id, "cards:read")
    txn = cards.record_transaction(db, card, body.txn_date, body.kind, body.amount, body.description, body.category)
    audit(db, p, f"card.{body.kind}", txn, amount=body.amount)
    db.commit()
    return dump(txn)


@router.post("/cards/{card_id}/statements", status_code=201, tags=["cards"])
def bill_card(card_id: str, p: Principal = Depends(require("cards:write")), db: Session = Depends(get_db)):
    card = fetch(db, p, Card, card_id, "cards:read")
    statement = cards.generate_statement(db, card)
    audit(db, p, "card.statement", statement, closing=statement.closing_balance)
    db.commit()
    return dump(statement)


@router.get("/statements/{statement_id}/csv", tags=["cards"])
def statement_csv(statement_id: str, p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    statement = db.scalar(select(CardStatement).where(CardStatement.id == statement_id,
                                                      CardStatement.org_id == p.org_id))
    if statement is None:
        raise NotFound("Statement")
    card = fetch(db, p, Card, statement.card_id, "cards:read")
    name = f"statement-{card.last4}-{statement.cycle_end}.csv"
    return Response(cards.statement_csv(db, card, statement), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/transactions", tags=["cards"])
def list_transactions(p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    last4 = dict(db.execute(scoped(p, Card, "cards:read").with_only_columns(Card.id, Card.last4)).all())
    query = (select(CardTransaction)
             .where(CardTransaction.org_id == p.org_id, CardTransaction.card_id.in_(last4))
             .order_by(CardTransaction.txn_date.desc()).limit(TRANSACTION_LIMIT))
    return [{**t, "last4": last4[t["card_id"]]} for t in dump_rows(db, query, CardTransaction)]
