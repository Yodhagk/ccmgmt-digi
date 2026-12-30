"""Role -> permission map. Endpoints check permissions, never role names.

`:own` permissions are restricted to the caller's own customer record.
"""

READ_ALL = {"customers:read", "cards:read", "loans:read", "payments:read", "reports:read"}
ADMIN = READ_ALL | {
    "customers:write", "kyc:write", "cards:write", "products:write", "loans:write",
    "loans:approve", "loans:disburse", "payments:write", "users:write", "audit:read",
}

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "super_admin": ADMIN,
    "org_admin": ADMIN,
    "bank_admin": READ_ALL | {"customers:write", "cards:write", "products:write"},
    "customer": {"self:read", "loans:apply:own", "cards:freeze:own"},
    "loan_officer": READ_ALL | {"customers:write", "loans:write"},
    "credit_analyst": READ_ALL | {"loans:approve"},
    "risk_officer": READ_ALL | {"kyc:write", "audit:read"},
    "collection_officer": READ_ALL,
    "finance_manager": READ_ALL | {"payments:write", "loans:disburse"},
    "support_executive": {"customers:read", "cards:read", "loans:read"},
    "auditor": READ_ALL | {"audit:read"},
    "read_only": READ_ALL,
}


def permissions_for(role: str) -> set[str]:
    return ROLE_PERMISSIONS.get(role, set())
