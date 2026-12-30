# FinEdge API and schema

Generated from FastAPI and SQLAlchemy. See /docs on the API server for request and response formats.

## Endpoints

- `POST /api/v1/auth/register` Register
- `POST /api/v1/auth/login` Login
- `POST /api/v1/auth/logout` Logout
- `GET /api/v1/auth/me` Me
- `GET /api/v1/users` List Users
- `POST /api/v1/users` Create User
- `GET /api/v1/customers` List Customers
- `POST /api/v1/customers` Create Customer
- `POST /api/v1/customers/{customer_id}/kyc` Set Kyc
- `GET /api/v1/card-products` List Products
- `POST /api/v1/card-products` Create Product
- `GET /api/v1/cards` List Cards
- `POST /api/v1/cards` Issue Card
- `GET /api/v1/cards/{card_id}` Get Card
- `POST /api/v1/cards/{card_id}/status` Set Card Status
- `POST /api/v1/cards/{card_id}/transactions` Add Transaction
- `POST /api/v1/cards/{card_id}/statements` Bill Card
- `GET /api/v1/statements/{statement_id}/csv` Statement Csv
- `GET /api/v1/transactions` List Transactions
- `GET /api/v1/loans` List Loans
- `POST /api/v1/loans` Apply Loan
- `GET /api/v1/loans/{loan_id}` Get Loan
- `POST /api/v1/loans/{loan_id}/decision` Decide Loan
- `POST /api/v1/loans/{loan_id}/disburse` Disburse Loan
- `GET /api/v1/loans/{loan_id}/foreclosure-quote` Quote
- `POST /api/v1/loans/{loan_id}/payments` Pay Loan
- `POST /api/v1/cards/{card_id}/payments` Pay Card
- `GET /api/v1/payments` List Payments
- `POST /api/v1/payments/{payment_id}/reverse` Reverse Payment
- `GET /api/v1/dashboard` Dashboard
- `POST /api/v1/debt/plan` Debt Plan
- `POST /api/v1/calculators/emi` Calc Emi
- `POST /api/v1/calculators/prepayment` Calc Prepayment
- `POST /api/v1/calculators/eligibility` Calc Eligibility
- `GET /api/v1/ledger/trial-balance` Trial Balance
- `GET /api/v1/audit-logs` Audit Logs
- `GET /health` Health

## Email verification and denomination

GET /api/v1/currencies returns code and locale from currency_rules. Registration accepts
currency (default INR) and persists it on organizations. GET /api/v1/auth/me returns currency,
locale and email_verified. Statement CSV rows include the currency code.

POST /api/v1/auth/register returns a challenge. Login does the same for unverified users.
POST /api/v1/auth/verify accepts challenge and code as strings. POST /api/v1/auth/resend
accepts challenge and returns a replacement challenge after a 60-second cooldown.
Each email_challenges row stores user_id, challenge, digest, sent and failures. Successful
verification consumes the challenge and creates a session. Browser requests using
X-Requested-With finedge receive an HttpOnly cookie and an authenticated flag.
Non-browser clients without this header also receive access_token.

## Account creation

- POST /api/v1/auth/register takes full_name, email and password. Set account_type to individual to create a private customer profile. Omit organization_name and employee_id for this mode.
- Workspace registration (the default) requires organization_name and creates a separate organization with an administrator. Matching a name or employee ID never grants access to an existing organization.
- POST /api/v1/users adds staff in the authenticated administrator's organization. Staff IDs are uppercased and generated if omitted. Customers have no employee ID.
- GET /api/v1/auth/me returns account_type, workspace_name, workspace_id and employee_id alongside the current user's identity. Each email has one login and one organization. An individual profile starts empty and does not import external bank records.

## Database tables

### organizations

| Column | Type | Nullable | Key |
|---|---|---|---|
| currency | VARCHAR(3) | False |  |
| account_type | VARCHAR(16) | False |  |
| name | VARCHAR(120) | False |  |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### audit_logs

| Column | Type | Nullable | Key |
|---|---|---|---|
| actor_id | VARCHAR(36) | False |  |
| actor_email | VARCHAR(254) | False |  |
| action | VARCHAR(60) | False |  |
| entity_type | VARCHAR(40) | False |  |
| entity_id | VARCHAR(36) | False |  |
| detail | JSON | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### card_products

| Column | Type | Nullable | Key |
|---|---|---|---|
| name | VARCHAR(120) | False |  |
| issuer_name | VARCHAR(120) | False |  |
| card_type | VARCHAR(20) | False |  |
| apr | BIGINT | False |  |
| min_due_pct | BIGINT | False |  |
| min_due_floor | BIGINT | False |  |
| late_fee | BIGINT | False |  |
| tax_rate_pct | BIGINT | False |  |
| due_days | INTEGER | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### journal_entries

| Column | Type | Nullable | Key |
|---|---|---|---|
| entry_date | DATE | False |  |
| description | VARCHAR(200) | False |  |
| source_type | VARCHAR(30) | False |  |
| source_id | VARCHAR(36) | False |  |
| reverses_id | VARCHAR(36) | True | journal_entries.id |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### users

| Column | Type | Nullable | Key |
|---|---|---|---|
| email_verified | BOOLEAN | False |  |
| employee_id | VARCHAR(40) | True | Unique within org_id |
| email | VARCHAR(254) | False |  |
| full_name | VARCHAR(120) | False |  |
| password_hash | VARCHAR(100) | False |  |
| role | VARCHAR(40) | False |  |
| is_active | BOOLEAN | False |  |
| token_version | INTEGER | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### customers

| Column | Type | Nullable | Key |
|---|---|---|---|
| user_id | VARCHAR(36) | True | users.id |
| full_name | VARCHAR(120) | False |  |
| email | VARCHAR(254) | False |  |
| monthly_income | BIGINT | False |  |
| monthly_expenses | BIGINT | False |  |
| kyc_status | VARCHAR(20) | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### journal_lines

| Column | Type | Nullable | Key |
|---|---|---|---|
| entry_id | VARCHAR(36) | False | journal_entries.id |
| account | VARCHAR(40) | False |  |
| debit | BIGINT | False |  |
| credit | BIGINT | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### cards

| Column | Type | Nullable | Key |
|---|---|---|---|
| customer_id | VARCHAR(36) | False | customers.id |
| product_id | VARCHAR(36) | False | card_products.id |
| last4 | VARCHAR(4) | False |  |
| expiry | DATE | False |  |
| credit_limit | BIGINT | False |  |
| balance | BIGINT | False |  |
| statement_day | INTEGER | False |  |
| opened_on | DATE | False |  |
| status | VARCHAR(20) | False |  |
| version | INTEGER | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### loans

| Column | Type | Nullable | Key |
|---|---|---|---|
| customer_id | VARCHAR(36) | False | customers.id |
| loan_type | VARCHAR(30) | False |  |
| principal | BIGINT | False |  |
| annual_rate | BIGINT | False |  |
| method | VARCHAR(10) | False |  |
| tenure_months | INTEGER | False |  |
| emi | BIGINT | False |  |
| late_fee | BIGINT | False |  |
| grace_days | INTEGER | False |  |
| outstanding_principal | BIGINT | False |  |
| status | VARCHAR(20) | False |  |
| dti_pct | BIGINT | True |  |
| created_by | VARCHAR(36) | False | users.id |
| decided_by | VARCHAR(36) | True | users.id |
| decision_note | VARCHAR(500) | True |  |
| disbursed_on | DATE | True |  |
| closed_on | DATE | True |  |
| version | INTEGER | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### card_statements

| Column | Type | Nullable | Key |
|---|---|---|---|
| card_id | VARCHAR(36) | False | cards.id |
| cycle_start | DATE | False |  |
| cycle_end | DATE | False |  |
| due_date | DATE | False |  |
| opening_balance | BIGINT | False |  |
| purchases | BIGINT | False |  |
| credits | BIGINT | False |  |
| fees | BIGINT | False |  |
| interest | BIGINT | False |  |
| tax | BIGINT | False |  |
| closing_balance | BIGINT | False |  |
| minimum_due | BIGINT | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### card_transactions

| Column | Type | Nullable | Key |
|---|---|---|---|
| card_id | VARCHAR(36) | False | cards.id |
| txn_date | DATE | False |  |
| kind | VARCHAR(20) | False |  |
| amount | BIGINT | False |  |
| description | VARCHAR(200) | False |  |
| category | VARCHAR(40) | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### payments

| Column | Type | Nullable | Key |
|---|---|---|---|
| customer_id | VARCHAR(36) | False | customers.id |
| loan_id | VARCHAR(36) | True | loans.id |
| card_id | VARCHAR(36) | True | cards.id |
| kind | VARCHAR(20) | False |  |
| method | VARCHAR(20) | False |  |
| reference | VARCHAR(80) | False |  |
| amount | BIGINT | False |  |
| paid_on | DATE | False |  |
| status | VARCHAR(20) | False |  |
| idempotency_key | VARCHAR(80) | False |  |
| request_hash | VARCHAR(64) | False |  |
| journal_entry_id | VARCHAR(36) | False | journal_entries.id |
| recorded_by | VARCHAR(36) | False | users.id |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### repayment_schedule

| Column | Type | Nullable | Key |
|---|---|---|---|
| loan_id | VARCHAR(36) | False | loans.id |
| number | INTEGER | False |  |
| due_date | DATE | False |  |
| principal_due | BIGINT | False |  |
| interest_due | BIGINT | False |  |
| penalty_due | BIGINT | False |  |
| principal_paid | BIGINT | False |  |
| interest_paid | BIGINT | False |  |
| penalty_paid | BIGINT | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |

### payment_allocations

| Column | Type | Nullable | Key |
|---|---|---|---|
| payment_id | VARCHAR(36) | False | payments.id |
| installment_id | VARCHAR(36) | True | repayment_schedule.id |
| component | VARCHAR(20) | False |  |
| amount | BIGINT | False |  |
| org_id | VARCHAR(36) | False | organizations.id |
| id | VARCHAR(36) | False | PK |
| created_at | DATETIME | False |  |
