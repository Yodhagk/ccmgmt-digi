"""Assembles the HTTP API.

Routers validate input, check permissions, scope reads and commit. Business rules live in `modules`.
"""
from fastapi import APIRouter

from .routers import calculators, cards, customers, identity, loans, payments, reporting, wallet

router = APIRouter(prefix="/api/v1")
for module in (identity, customers, cards, loans, payments, reporting, calculators, wallet):
    router.include_router(module.router)
