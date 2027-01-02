from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import schemas as s
from ..core.access import fetch, scoped
from ..core.db import get_db
from ..core.security import Principal, current_principal, require
from ..models import Customer
from ..modules import customers
from ..serializers import dump, dump_rows

router = APIRouter(tags=["customers"])


@router.get("/customers")
def list_customers(p: Principal = Depends(current_principal), db: Session = Depends(get_db)):
    return dump_rows(db, scoped(p, Customer, "customers:read").order_by(Customer.full_name), Customer)


@router.post("/customers", status_code=201)
def create_customer(body: s.CustomerCreate, p: Principal = Depends(require("customers:write")),
                    db: Session = Depends(get_db)):
    customer = customers.create(db, p, body.model_dump())
    db.commit()
    return dump(customer)


@router.post("/customers/{customer_id}/kyc")
def set_kyc(customer_id: str, body: s.KycUpdate, p: Principal = Depends(require("kyc:write")),
            db: Session = Depends(get_db)):
    customer = fetch(db, p, Customer, customer_id, "customers:read")
    customers.set_kyc(db, p, customer, body.status)
    db.commit()
    return dump(customer)
