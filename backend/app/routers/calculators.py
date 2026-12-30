from datetime import date

from fastapi import APIRouter, Depends

from .. import schemas as s
from ..core.security import Principal, current_principal
from ..finance import engine
from ..serializers import to_json
from .common import calc

router = APIRouter(prefix="/calculators", tags=["calculators"])


def _first_due() -> date:
    return engine.add_months(date.today(), 1)


@router.post("/emi")
def calc_emi(body: s.EmiRequest, _: Principal = Depends(current_principal)):
    rows = calc(engine.amortize, body.principal, body.annual_rate, body.months, _first_due(), body.method)
    interest = engine.total_interest(rows)
    return to_json({
        "emi": engine.emi(body.principal, body.annual_rate, body.months, body.method),
        "total_interest": interest, "total_payment": body.principal + interest,
        "schedule": [{"number": r.number, "due_date": r.due_date, "principal": r.principal,
                      "interest": r.interest, "balance": r.balance} for r in rows],
    })


@router.post("/prepayment")
def calc_prepayment(body: s.PrepaymentRequest, _: Principal = Depends(current_principal)):
    return to_json(calc(engine.prepayment_savings, body.principal, body.annual_rate, body.months,
                        body.prepayment, _first_due()))


@router.post("/eligibility")
def calc_eligibility(body: s.EligibilityRequest, _: Principal = Depends(current_principal)):
    return to_json(calc(engine.eligible_principal, body.monthly_income, body.existing_emi, body.annual_rate,
                        body.months, body.max_dti_pct))
