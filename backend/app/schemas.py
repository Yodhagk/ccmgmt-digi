from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

Amount = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
NonNegative = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
Percent = Annotated[Decimal, Field(ge=0, le=100, max_digits=7, decimal_places=4)]
Password = Annotated[str, Field(min_length=10, max_length=72)]
Name = Annotated[str, Field(min_length=2, max_length=120)]
Months = Annotated[int, Field(ge=1, le=480)]
Method = Literal["reducing", "flat"]
LoanType = Literal["personal", "home", "vehicle", "education", "business", "gold", "mortgage",
                   "against_property", "consumer_durable", "card_emi"]


class In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


EmployeeId = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")]


class Challenge(In):
    challenge: str = Field(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]+$")


class Confirm(Challenge):
    code: str = Field(pattern=r"^[0-9]{6}$")


class Register(In):
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    account_type: Literal["individual", "workspace"] = "workspace"
    organization_name: Name | None = None
    employee_id: EmployeeId | None = None
    full_name: Name
    email: EmailStr
    password: Password

    @model_validator(mode="after")
    def validate_account(self):
        if self.account_type == "workspace" and not self.organization_name:
            raise ValueError("Workspace name is required")
        if self.account_type == "individual" and (self.organization_name or self.employee_id):
            raise ValueError("Individual accounts cannot specify an employer")
        return self


class Login(In):
    email: EmailStr
    password: str = Field(max_length=72)


class UserCreate(In):
    employee_id: EmployeeId | None = None
    full_name: Name
    email: EmailStr
    password: Password
    role: Literal["org_admin", "bank_admin", "loan_officer", "credit_analyst", "risk_officer",
                  "collection_officer", "finance_manager", "support_executive", "auditor", "read_only"]


class CustomerCreate(In):
    full_name: Name
    email: EmailStr
    monthly_income: NonNegative = Decimal("0")
    monthly_expenses: NonNegative = Decimal("0")
    portal_password: Password | None = None


class KycUpdate(In):
    status: Literal["pending", "verified", "rejected"]


class ProductCreate(In):
    name: Name
    issuer_name: Name
    card_type: Literal["credit", "secured", "corporate"] = "credit"
    apr: Percent
    min_due_pct: Percent = Decimal("5")
    min_due_floor: NonNegative = Decimal("200")
    late_fee: NonNegative = Decimal("500")
    tax_rate_pct: Percent = Decimal("18")
    due_days: int = Field(20, ge=1, le=28)


class CardCreate(In):
    customer_id: str
    product_id: str
    last4: str = Field(pattern=r"^\d{4}$")
    expiry: date
    credit_limit: Amount
    statement_day: int = Field(ge=1, le=28)
    opened_on: date


class LinkedCardCreate(In):
    """No field accepts a full card number, expiry or security code."""

    country: str = Field(pattern=r"^[A-Z]{2}$")
    bank_name: Name
    nickname: str = Field(min_length=1, max_length=60)
    network: Literal["visa", "mastercard", "amex", "rupay", "discover", "jcb", "unionpay", "other"]
    last4: str = Field(pattern=r"^[0-9]{4}$")
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    credit_limit: Amount | None = None


class CardStatus(In):
    status: Literal["active", "frozen", "closed"]


class TransactionCreate(In):
    txn_date: date
    kind: Literal["purchase", "refund"] = "purchase"
    amount: Amount
    description: str = Field(min_length=1, max_length=150)
    category: Literal["groceries", "travel", "dining", "shopping", "utilities", "fuel", "health", "other"] = "other"


class LoanApply(In):
    customer_id: str
    loan_type: LoanType
    principal: Amount
    annual_rate: Percent
    tenure_months: Months
    method: Method = "reducing"


class Decision(In):
    approve: bool
    note: str = Field(min_length=3, max_length=500)


class Disburse(In):
    disbursed_on: date
    first_due: date | None = None


class PaymentCreate(In):
    amount: Amount
    paid_on: date
    method: Literal["upi", "neft", "rtgs", "imps", "cheque", "cash", "net_banking"]
    reference: str = Field(min_length=3, max_length=80)
    kind: Literal["installment", "prepayment", "foreclosure"] = "installment"
    prepay_option: Literal["reduce_tenure", "reduce_emi"] | None = None


class Reason(In):
    reason: str = Field(min_length=3, max_length=150)


class EmiRequest(In):
    principal: Amount
    annual_rate: Percent
    months: Months
    method: Method = "reducing"


class PrepaymentRequest(In):
    principal: Amount
    annual_rate: Percent
    months: Months
    prepayment: Amount


class EligibilityRequest(In):
    monthly_income: Amount
    existing_emi: NonNegative = Decimal("0")
    annual_rate: Percent
    months: Months
    max_dti_pct: Percent = Decimal("50")


class PayoffRequest(In):
    extra_monthly: NonNegative = Decimal("0")
    customer_id: str | None = None
