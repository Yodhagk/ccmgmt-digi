from datetime import date
from decimal import Decimal as D

import pytest

from app.finance import engine


def test_emi_matches_published_reference_value():
    assert engine.emi(D("100000"), D("12"), 12) == D("8884.88")


def test_zero_rate_and_flat_rate():
    assert engine.emi(D("12000"), D("0"), 12) == D("1000.00")
    assert engine.emi(D("12000"), D("10"), 12, "flat") == D("1100.00")


@pytest.mark.parametrize("method", ["reducing", "flat"])
def test_schedule_repays_principal_to_the_paisa(method):
    rows = engine.amortize(D("100000.01"), D("13.75"), 37, date(2026, 1, 31), method)
    assert len(rows) == 37
    assert sum(r.principal for r in rows) == D("100000.01")
    assert rows[-1].balance == 0


def test_month_end_and_leap_year():
    assert engine.add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert engine.add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    rows = engine.amortize(D("3000"), D("12"), 3, date(2028, 1, 31))
    assert [r.due_date for r in rows] == [date(2028, 1, 31), date(2028, 2, 29), date(2028, 3, 31)]


def test_prepayment_shortens_tenure_and_saves_interest():
    result = engine.prepayment_savings(D("500000"), D("11"), 60, D("100000"), date(2027, 1, 1))
    assert result["reduce_tenure"]["months"] < 60
    assert result["reduce_tenure"]["interest_saved"] > result["reduce_emi"]["interest_saved"] > 0


def test_avalanche_costs_no_more_than_snowball():
    debts = [engine.Debt("big-expensive", D("100000"), D("36"), D("3500")),
             engine.Debt("small-cheap", D("20000"), D("10"), D("1000"))]
    plans = {s: engine.payoff_plan(debts, D("5000"), s, date(2027, 1, 1))
             for s in ("avalanche", "snowball", "minimum")}
    assert plans["avalanche"]["total_interest"] <= plans["snowball"]["total_interest"]
    assert plans["snowball"]["total_interest"] < plans["minimum"]["total_interest"]
    assert plans["snowball"]["payoff_order"][0] == "small-cheap"


def test_payments_below_interest_are_reported_as_never_clearing():
    plan = engine.payoff_plan([engine.Debt("x", D("100000"), D("48"), D("100"))], D("0"), "minimum", date(2027, 1, 1))
    assert plan["feasible"] is False and plan["debt_free_date"] is None


def test_floats_and_bad_input_are_rejected():
    with pytest.raises(ValueError):
        engine.emi(D("0"), D("12"), 12)
    with pytest.raises(ValueError):
        engine.emi(D("10"), D("-1"), 12)
