# Architecture

```mermaid
flowchart LR
  B[Browser] --> W[Next.js web]
  W -- "/api proxy, same origin" --> A[FastAPI]
  A --> D[(PostgreSQL / SQLite)]
```

## Layout

| Path | Responsibility |
| --- | --- |
| `backend/app/finance/engine.py` | Pure decimal calculations: EMI, schedules, payoff plans |
| `backend/app/modules/` | Business rules and cross-account read models |
| `backend/app/routers/` | HTTP, permissions, tenant scoping, transaction commit |
| `backend/app/core/` | Config, database, security, roles |
| `backend/migrations/` | Alembic migrations, including append-only triggers |
| `frontend/src/app/` | Screens |

The API layer commits once per request, so a business change, its journal entry and its audit row
succeed or fail together. There are no background workers or events yet.

## Data model

```mermaid
erDiagram
  ORGANIZATION ||--o{ USER : has
  ORGANIZATION ||--o{ CUSTOMER : has
  USER |o--o| CUSTOMER : "portal login"
  CUSTOMER ||--o{ CARD : holds
  CARD_PRODUCT ||--o{ CARD : "billing rules"
  CARD ||--o{ CARD_TRANSACTION : has
  CARD ||--o{ CARD_STATEMENT : has
  CUSTOMER ||--o{ LOAN : takes
  LOAN ||--o{ INSTALLMENT : "schedule"
  CUSTOMER ||--o{ PAYMENT : makes
  PAYMENT ||--o{ PAYMENT_ALLOCATION : splits
  INSTALLMENT |o--o{ PAYMENT_ALLOCATION : receives
  PAYMENT }o--|| JOURNAL_ENTRY : posts
  JOURNAL_ENTRY ||--o{ JOURNAL_LINE : has
  ORGANIZATION ||--o{ AUDIT_LOG : records
```

Every table except `organizations` carries `org_id`. Money is stored as integer paise, rates as
integers with four decimal places. Floats are rejected.

## Business rules

These are working assumptions. **Confirm each against your issuer and lender policies.**

**Loans**
- Lifecycle: applied, approved or rejected, active (disbursed), closed.
- Maker-checker: the creator of an application cannot decide it. Approval needs verified KYC.
- Monthly-rest interest; the last installment absorbs rounding.
- Payments apply to the oldest installment first: late fee, interest, principal. At most one installment ahead.
- Late fee once per installment, after the grace period, judged against the payment date.
- Prepayment (reducing-balance only) needs no amount due; it reduces principal and rebuilds the schedule.
- Foreclosure collects principal, interest accrued by day and late fees; unearned interest is waived. No foreclosure charge.
- Interest and fees are booked as income when received (cash basis).

**Cards**
- No interest if the previous statement was paid in full by its due date; otherwise daily balance x APR / 365.
- Late fee if the previous minimum was not paid by its due date. Tax applies to interest and fees.
- Nothing can be dated inside a billed cycle.
- Card status is local only; no issuer network is called.

**Ledger**
- Every entry balances. Entries, lines and audit rows cannot be updated or deleted (ORM guard and database triggers).
- Corrections are reversal entries.

| Event | Debit | Credit |
| --- | --- | --- |
| Loan disbursement | loan_receivable | cash_clearing |
| Loan payment | cash_clearing | loan_receivable, interest_income, fee_income |
| Card purchase | card_receivable | merchant_settlement |
| Card refund | merchant_settlement | card_receivable |
| Card charges | card_receivable | interest_income, fee_income, tax_payable |
| Card payment | cash_clearing | card_receivable |

## Security

In place: bcrypt password hashes; short-lived JWT in an HttpOnly, SameSite=Strict cookie (Secure outside
development); custom-header CSRF check; logout revokes tokens; failed sign-in limit; permission checks and
tenant scoping on the server; strict input schemas; parameterized queries; CSV formula escaping; only the
last four card digits are accepted; payment idempotency and optimistic locking.

**Not in place (do not use with real data):** MFA, single sign-on, TLS termination, encryption at rest,
secrets manager, general API rate limiting, Content-Security-Policy, dependency and image scanning in a
running pipeline, backups, anomaly detection, penetration test. The sign-in limit is per process, and
behind the web proxy all users share one client address. Organization registration is open to anyone who
can reach the API.

## Public entry and application boundary

Render / dynamically with a fresh script nonce on each document response. A small client component displays synthetic
card and loan examples. It reads no session or tenant data. /login handles
registration and sign-in. /overview enters the existing protected route group.
Keep all authorization in FastAPI. Cache versioned static assets at the CDN.
Exclude HTML, route data and API responses from shared caches. Preserve the
Content-Security-Policy response header and its matching script nonces.
The production script policy excludes inline event handlers and eval.
Inline styles remain available for charts. See the
[OWASP Secure Headers Project](https://owasp.org/projects/secure-headers-project).

Regional examples are public illustrations. They change neither account currency
nor data handling. Before launching in a jurisdiction, document applicable
requirements, hosting and transfer locations, retention, deletion, incident
response and privacy contacts. Record independent review before making any
certification, data residency or compliance claim.

The API contract lives at /openapi.json on FastAPI. After POST /api/v1/auth/login,
GET /api/v1/auth/me identifies the operator. GET /api/v1/cards and GET /api/v1/loans
supply the portfolios. See backend/app/models.py for columns and relationships
and Alembic for deployed constraints.

For growth, run multiple web and API replicas behind a load balancer with
a shared PostgreSQL primary. Budget connection pools across replicas. Measure
tenant-level query latency, lock waits and write throughput under load before
moving reports to replicas. Keep balance checks and ledger writes on the primary.
Validate recovery from backups and test tenant isolation before any live pilot.

## File structure

```text
backend/
  app/
    main.py         app, error handling, security headers, /health
    api.py          assembles the routers
    routers/        validation, permissions, tenant scoping, commit (one file per area)
    schemas.py      request validation
    serializers.py  response conversion
    models.py       tables, constraints, indexes, append-only guards
    core/           config, database types, security, roles, scoped queries
    finance/        pure calculations
    modules/        business rules: identity, customers, cards, loans, payments, ledger, reporting
    seed.py         synthetic demo data
  migrations/       Alembic
  tests/            engine, workflow and concurrency tests
frontend/
  src/app/          routes: public /, /login and the signed-in group (app)/
  src/components/   ui, forms, charts
  src/lib/          API client and formatting
  e2e/              Playwright and accessibility tests
docs/               this file, API-SCHEMA, GUIDE, TRACKER
```

Endpoints and table definitions: [API-SCHEMA.md](API-SCHEMA.md) (a snapshot; `/openapi.json` is authoritative).

## UI architecture

```mermaid
flowchart TD
  Root[Root layout: theme, query provider] --> Public["/ and /login"]
  Root --> Shell["(app) layout: session check, sidebar, Ctrl+K"]
  Shell --> Pages[Route pages]
  Pages --> Hooks["useApi / useWrite (TanStack Query)"]
  Pages --> UI["Page, Panel, Table, Form, Modal"]
  Hooks --> API["/api/v1"]
```

- Server state lives only in the query cache. A successful write refetches all of it, because balances are related.
- `useMe().can()` hides what a user cannot do. The API enforces it.
- Forms use React Hook Form and Zod. Money travels as strings; the server does all arithmetic.
- `Load` gives every page the same loading and error states.

## Scaling plan

The API keeps no session state, so it can run as several copies behind a load balancer. **No load test has
been run, so no user or request capacity is claimed.** In order of need:

| Limit today | Change |
| --- | --- |
| Customer, card, loan and payment lists return every row | Cursor pagination and server-side search, with matching UI |
| Staff overview loads every open account into memory | SQL aggregates, or summary rows updated on write |
| Late fees are written when a loan is read | Scheduled worker; reads become read-only |
| Trial balance sums every journal line | Periodic balance snapshots |
| Sign-in limit is held in process memory | Redis |
| One database for everything | Connection pooler, then read replicas for reports; partition large tables by date |

Keep the modular monolith until measurement shows one module needs to scale on its own.
