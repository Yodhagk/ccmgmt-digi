"""The one place API responses are converted to JSON-safe values. Decimals become strings."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Select
from sqlalchemy.orm import Session

from .finance import engine
from .models import Card

HIDDEN = ("password_hash", "token_version", "idempotency_key", "request_hash", "org_id", "version")


def to_json(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: to_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [to_json(v) for v in value]
    return value


def dump(obj, *extra: str) -> dict:
    """An ORM row's columns, minus internal ones, plus named attributes."""
    data = {c.key: getattr(obj, c.key) for c in obj.__table__.columns}
    for name in extra:
        data[name] = getattr(obj, name)
    for name in HIDDEN:
        data.pop(name, None)
    return to_json(data)


def dump_rows(db: Session, query: Select, model) -> list[dict]:
    """`dump` for read-only lists: selects the visible columns without building ORM objects."""
    columns = [c for c in model.__table__.columns if c.key not in HIDDEN]
    return [to_json(dict(row)) for row in db.execute(query.with_only_columns(*columns)).mappings()]


def card_view(card: Card, due: dict | None) -> dict:
    product = card.product
    return to_json({
        **dump(card), "issuer_name": product.issuer_name, "product_name": product.name,
        "card_type": product.card_type, "apr": product.apr,
        "available": max(card.credit_limit - card.balance, engine.ZERO),
        "utilization_pct": engine.utilization(card.balance, card.credit_limit),
        "due": due,
    })
