"""Pure financial calculations. Decimal only; no I/O, no database."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
HUNDRED = Decimal("100")
MAX_SIMULATION_MONTHS = 600


def money(value: Decimal | int | str) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def monthly_rate(annual_rate_pct: Decimal) -> Decimal:
    return Decimal(annual_rate_pct) / HUNDRED / Decimal(12)


def add_months(start: date, months: int) -> date:
    """Month arithmetic that clamps to month end (31 Jan + 1 -> 28/29 Feb)."""
    index = start.month - 1 + months
    year, month = start.year + index // 12, index % 12 + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def emi(principal: Decimal, annual_rate_pct: Decimal, months: int, method: str = "reducing") -> Decimal:
    if principal <= 0 or months <= 0:
        raise ValueError("principal and months must be positive")
    if annual_rate_pct < 0:
        raise ValueError("interest rate cannot be negative")
    rate = monthly_rate(annual_rate_pct)
    if method == "flat":
        return money((principal + principal * rate * months) / months)
    if rate == 0:
        return money(principal / months)
    factor = (1 + rate) ** months
    return money(principal * rate * factor / (factor - 1))


@dataclass(frozen=True)
class Installment:
    number: int
    due_date: date
    principal: Decimal
    interest: Decimal
    balance: Decimal

    @property
    def total(self) -> Decimal:
        return self.principal + self.interest


def amortize(
    principal: Decimal,
    annual_rate_pct: Decimal,
    months: int,
    first_due: date,
    method: str = "reducing",
    payment: Decimal | None = None,
) -> list[Installment]:
    """Monthly-rest schedule. The final installment absorbs rounding differences.

    `payment` fixes the EMI (used to shorten tenure after a prepayment); the schedule
    then ends as soon as the principal is repaid.
    """
    principal = money(principal)
    rate = monthly_rate(annual_rate_pct)
    instalment = payment if payment is not None else emi(principal, annual_rate_pct, months, method)
    flat_interest = money(principal * rate) if method == "flat" else None
    balance = principal
    rows: list[Installment] = []
    for number in range(1, months + 1):
        interest = flat_interest if flat_interest is not None else money(balance * rate)
        part = instalment - interest
        if part <= 0:
            raise ValueError("installment does not cover the interest")
        if number == months or part >= balance:
            part = balance
        balance -= part
        rows.append(Installment(number, add_months(first_due, number - 1), part, interest, balance))
        if balance == 0:
            break
    return rows


def total_interest(rows: Iterable[Installment]) -> Decimal:
    return sum((r.interest for r in rows), ZERO)


def prepayment_savings(
    principal: Decimal, annual_rate_pct: Decimal, months: int, prepayment: Decimal, first_due: date
) -> dict:
    if not ZERO < prepayment < principal:
        raise ValueError("prepayment must be between zero and the principal")
    base_emi = emi(principal, annual_rate_pct, months)
    base = amortize(principal, annual_rate_pct, months, first_due)
    reduced = principal - prepayment
    shorter = amortize(reduced, annual_rate_pct, months, first_due, payment=base_emi)
    smaller = amortize(reduced, annual_rate_pct, months, first_due)
    base_interest = total_interest(base)
    return {
        "current_emi": base_emi,
        "current_interest": base_interest,
        "reduce_tenure": {
            "months": len(shorter),
            "emi": base_emi,
            "interest_saved": base_interest - total_interest(shorter),
        },
        "reduce_emi": {
            "months": months,
            "emi": emi(reduced, annual_rate_pct, months),
            "interest_saved": base_interest - total_interest(smaller),
        },
    }


def eligible_principal(
    monthly_income: Decimal,
    existing_emi: Decimal,
    annual_rate_pct: Decimal,
    months: int,
    max_dti_pct: Decimal = Decimal("50"),
) -> dict:
    if monthly_income <= 0 or months <= 0:
        raise ValueError("income and months must be positive")
    capacity = max(money(monthly_income * max_dti_pct / HUNDRED - existing_emi), ZERO)
    rate = monthly_rate(annual_rate_pct)
    if rate == 0:
        principal = money(capacity * months)
    else:
        factor = (1 + rate) ** months
        principal = money(capacity * (factor - 1) / (rate * factor))
    return {"max_emi": capacity, "max_principal": principal}


def debt_to_income(monthly_obligations: Decimal, monthly_income: Decimal) -> Decimal | None:
    if monthly_income <= 0:
        return None
    return money(monthly_obligations / monthly_income * HUNDRED)


def utilization(balance: Decimal, limit: Decimal) -> Decimal:
    if limit <= 0:
        return ZERO
    return money(max(balance, ZERO) / limit * HUNDRED)


@dataclass(frozen=True)
class Debt:
    name: str
    balance: Decimal
    annual_rate_pct: Decimal
    minimum_payment: Decimal


def payoff_plan(debts: list[Debt], extra_monthly: Decimal, strategy: str, start: date) -> dict:
    """Simulate repaying several debts with a fixed monthly budget.

    avalanche: highest rate first. snowball: smallest balance first.
    minimum: only each debt's own payment, nothing rolled over (the baseline).
    """
    if strategy not in {"avalanche", "snowball", "minimum"}:
        raise ValueError("unknown strategy")
    balances = [money(d.balance) for d in debts]
    budget = sum((d.minimum_payment for d in debts), ZERO) + extra_monthly
    interest_total = ZERO
    timeline: list[dict] = []
    cleared: list[str] = []
    month = 0
    while any(b > 0 for b in balances):
        month += 1
        if month > MAX_SIMULATION_MONTHS:
            return {"strategy": strategy, "feasible": False, "months": None, "debt_free_date": None,
                    "total_interest": None, "payoff_order": cleared, "timeline": timeline}
        for i, debt in enumerate(debts):
            if balances[i] > 0:
                interest = money(balances[i] * monthly_rate(debt.annual_rate_pct))
                balances[i] += interest
                interest_total += interest
        available = budget
        for i, debt in enumerate(debts):
            pay = min(debt.minimum_payment, balances[i], available)
            balances[i] -= pay
            available -= pay
        if strategy != "minimum":
            if strategy == "avalanche":
                order = sorted(range(len(debts)), key=lambda i: (-debts[i].annual_rate_pct, balances[i]))
            else:
                order = sorted(range(len(debts)), key=lambda i: (balances[i], -debts[i].annual_rate_pct))
            for i in order:
                pay = min(balances[i], available)
                balances[i] -= pay
                available -= pay
        for i, debt in enumerate(debts):
            if balances[i] == 0 and debt.balance > 0 and debt.name not in cleared:
                cleared.append(debt.name)
        timeline.append({"month": month, "date": add_months(start, month), "balance": sum(balances, ZERO)})
    return {
        "strategy": strategy,
        "feasible": True,
        "months": month,
        "debt_free_date": add_months(start, month),
        "total_interest": interest_total,
        "payoff_order": cleared,
        "timeline": timeline,
    }
