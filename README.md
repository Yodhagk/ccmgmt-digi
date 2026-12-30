# AINexusOps FinEdge

Card and loan management: a FastAPI modular monolith with a Next.js front end.

**Status: early foundation, for development with synthetic data only.** It moves no money, connects to
no bank or payment provider, and has had no security or compliance review. See
[docs/TRACKER.md](docs/TRACKER.md) for what is and is not built.

## Registration and currency settings

Configure STARTTLS email delivery before accepting registrations. For local runs use backend/.env
(see backend/.env.example), or set the same variables in the root .env for Compose.
Set FINEDGE_SMTP_HOST, FINEDGE_SMTP_PORT (default 587), FINEDGE_MAIL_FROM and, for authenticated
SMTP, FINEDGE_SMTP_USER and FINEDGE_SMTP_PASSWORD. Use a private random FINEDGE_JWT_SECRET
shared by all replicas. Keep credentials outside version control. Restart the API after changes.

New registrations and the first sign-in for unverified existing or provisioned users require
a six-digit email code. If email delivery fails, registration rolls back. Sign in with the
original email and password to resume a pending verification. Fresh synthetic demo fixtures
are preverified. Playwright uses a separate test-only mailbox. It never sends external mail.

Choose the currency when registering. Staff and portal customers inherit the workspace currency.
Browser language suggests a database locale match. Existing ledgers remain INR. The catalog
contains 32 two-decimal currencies. No exchange rates, automatic conversions, jurisdictional
tax calculations or compliance determinations are inferred from a currency selection.

## Run locally (no Docker)

Needs Python 3.10+ and Node 20.10+. PowerShell, from the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m app.seed
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. API documentation is at http://127.0.0.1:8000/docs.

## Demo accounts

Password for all: `Demo@Passw0rd` (seeding is refused outside development).

| Email (`@demo.finedge.example`) | Can |
| --- | --- |
| `admin` | Everything, including users, ledger and audit log |
| `officer` | Add customers, create loan applications |
| `analyst` | Approve or reject applications |
| `finance` | Disburse, record and reverse payments |
| `auditor` | Read, including the audit log |
| `customer` | Own cards and loans, apply for a loan, freeze a card |

## Docker Compose

Copy `.env.example` to `.env`, fill it in, then `docker compose up --build`.
To load demo data: `docker compose exec api python -m app.seed`.
**These Docker files have not been run**: the development machine has no Docker.

## Tests

```powershell
cd backend; .\.venv\Scripts\python -m pytest
cd frontend; npm run e2e        # uses installed Microsoft Edge
```

## Documentation

- [Architecture, data model and business rules](docs/ARCHITECTURE.md)
- [User and administrator guide](docs/GUIDE.md)
- [Implementation tracker](docs/TRACKER.md)
