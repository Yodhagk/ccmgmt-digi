# Implementation tracker

## Done (covered by automated tests)

| Feature | Acceptance criterion |
| --- | --- |
| Sign-in, 12 roles, tenant isolation | Another organization gets 404 on records it does not own |
| Customers, manual KYC status | No approval or card issue without verified KYC |
| Loan origination to closure | Maker-checker enforced; schedule repays principal to the paisa |
| Late fee, partial payment, prepayment, foreclosure | Ledger stays balanced after each |
| Card issue, freeze, limit, billing, CSV statement | Grace, interest, late fee and tax match the rules |
| Manual payments and reversal | Replayed idempotency key records once |
| Append-only ledger, audit log, trial balance | Update or delete raises |
| EMI, comparison, prepayment, eligibility calculators | Matches reference values |
| Snowball / avalanche debt planner | Avalanche never costs more interest |
| Overview, light/dark/system, Ctrl+K, mobile layout | Automated WCAG checks pass on staff pages |

Automated accessibility checks find only some WCAG 2.2 problems; a manual audit is still needed.

## Partly done
- Roles: all are defined, but collection, support and risk roles have no screens of their own.
- Roadmap phase 1: no onboarding flow, MFA or identity provider.
- Card types: credit, secured and corporate only.
- Loans: no overdraft, line of credit or BNPL (these are revolving, not installment).

## Not started
Keycloak/OIDC, MFA, passkeys; documents and statement import; OCR; AI assistant; notifications; payment
gateway, UPI/NACH, webhooks, reconciliation, receipts; disputes, rewards, card replacement, limit requests,
add-on cards, transaction-to-EMI conversion; restructuring, rate revision, moratorium, top-up, collateral,
guarantors, settlement, sanction letter, closure certificate/NOC; configurable approval workflows;
collections; risk and fraud; support tickets; budgets and goals; reports with PDF/Excel export; remaining
calculators; admin configuration, feature flags, monitoring; Celery, Redis, object storage, WebSockets;
Terraform, Kubernetes, deployment pipeline, observability, backup and restore; performance and security testing.

## Known defects and limits
- Lists are not paginated (transactions and audit log are capped).
- Late fees are assessed when a loan is viewed or paid; there is no daily job.
- A card payment entered after its cycle is billed must be dated later, which can leave interest or a late
  fee that needs a manual correction. There is no charge-waiver action yet.
- Users cannot be deactivated or reset their password from the UI.
- Not verified: PostgreSQL, Docker images, Compose, Jenkinsfile.

## Dependencies and decisions needed
1. **Who operates it?** Built as a lender's or issuer's system. A consumer app tracking cards from other
   banks needs a different ownership model (no ledger, customer-entered balances).
2. Confirmed billing and loan rules (see ARCHITECTURE.md).
3. Licensed payment, KYC and account-aggregator providers, with sandbox credentials.
4. AWS account and identity provider choice.
5. One repository was used for now; splitting into the six in the brief can follow.

## Suggested next steps
1. Run on PostgreSQL through Compose and add it to CI.
2. MFA / identity provider, user lifecycle.
3. Documents with sanction letter and NOC.
4. Scheduled jobs and notifications (due dates, late fees, statements).

## My wallet (added 2026-12-30)
Done and tested: private per-user cards across 22 countries; CSV and text-PDF statement upload (including
password-protected); rule-based charges, regular payments and credit limit; dev mail folder.
Not done: AI/LLM analysis (rules only); scanned-image statements (no OCR); testing against real bank
statement layouts; combined totals across currencies; PostgreSQL and Docker runs.
