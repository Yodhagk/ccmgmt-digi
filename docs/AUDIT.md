# Code audit

Scope: all backend and frontend source. The author of the audit also wrote most of this code, so it is
not an independent review.

## How it fits together

```mermaid
flowchart TD
  Page[Next.js page] --> Q["TanStack Query (lib/api.ts)"]
  Q -- "/api proxy + session cookie" --> R[routers: validate, authorize, scope]
  R --> M[modules: business rules]
  M --> F[finance: pure decimal maths]
  M --> DB[(models / database)]
  R --> Ser[serializers: Decimal to string]
```

**Write path, a loan payment:** router checks `payments:write` and fetches the loan inside the tenant;
`payments.record` checks the idempotency key and reference, assesses late fees, allocates to installments
(`loans`), posts a balanced journal entry (`ledger`) and writes the audit row; the router commits once.

**Read path, the overview:** router calls `reporting.dashboard`, which reads the visible cards and loans,
their schedules and latest statements in batches, and returns decimals that the serializer turns to strings.

## Fixed in this pass (behavior unchanged)

| Problem | Change |
| --- | --- |
| `api.py` held every route, plus business rules, reporting and CSV export (about 500 lines) | One router per area; rules moved to `modules` |
| Dashboard ran queries per loan and per card: 156 with 50 of each | Batched: 9 |
| Card list ran a query per card: 53 with 50 cards | Batched: 5 |
| Interest and spending totals summed row by row in Python | SQL `SUM` / `GROUP BY` |
| Loan list loaded every customer name in the organization | Only the customers in the result |
| Statement CSV read the card's whole history | Reads from the cycle start |
| Login creation written three times | `modules/identity.py` |
| Decimal-to-text conversion written three ways | `serializers.py` |
| Minimum-payment formula written twice | `cards.minimum_payment` |
| Sign-in limiter kept a key for every address tried | Empty and expired keys are dropped |

Evidence: the API schema and responses to every read endpoint and calculator, for three roles on the demo
data, were identical before and after. Writes are covered by the test suite, not by that comparison. A new
test fails if list or summary query counts grow with the number of accounts.

## Payment races, fixed afterwards (behavior changed)

| Problem | Change |
| --- | --- |
| Two simultaneous payments on different accounts could share one bank reference | Unique index on organization, method and reference for recorded payments |
| A simultaneous retry with the same idempotency key got an error | The loser rolls back and returns the original payment |

`tests/test_payment_races.py` reproduces both and failed before the fix. It runs on SQLite; PostgreSQL is
untested.

## Open problems (each changes behavior, so not done here)

Ordered by importance.

1. **Reading a loan writes late fees.** GETs take write locks and cannot use a replica. Fix: scheduled job.
2. **Lists are unbounded or silently capped** (500 transactions, 200 audit rows). Fix: cursor pagination and
   search in API and UI together.
3. **Very large tenants:** ID lists in `IN (...)` hit database parameter limits (tens of thousands).
   Fix: join on the scoped query, with an explicit sort tie-breaker.
4. **Card detail returns the full history.** Fix: paginate its transactions and statements.
5. **Statuses, kinds and roles are bare strings.** A typo is found only at run time. Fix: enums plus
   database check constraints.
6. **Frontend data is typed `any`**, so an API change does not fail the build. Fix: add response models in
   FastAPI and generate TypeScript types from the schema.
7. **Option lists are duplicated** between `schemas.py` and the pages (loan types, roles, categories,
   payment methods). Fix: generate them from the same schema.
8. **Sign-in limiter is per process.** Fix: Redis before running more than one API instance.

## Refactoring strategy

Do items 6 and 7 first (safer changes afterwards), then 2 and 4, then 1.
Before each, record current responses, make one change, and compare. Keep the modular monolith.
