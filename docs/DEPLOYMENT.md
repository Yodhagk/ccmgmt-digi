# Releasing FinEdge: dev, UAT, production (on-premises)

None of these files has been run yet: no Docker host or PostgreSQL server was available while writing them.
Treat the first dev deployment as their test.

## Each server, once
1. Install Docker Engine with the compose plugin, and git. Create a `deploy` user in the `docker` group.
2. Clone the repository to `/opt/finedge`.
3. Copy `deploy/env/<env>.env.example` to `deploy/env/<env>.env`, fill it in and `chmod 600` it.
4. UAT and production: put `fullchain.pem` and `privkey.pem` in `TLS_CERT_DIR`. An internal CA is fine
   if users' machines trust it.

## Release by hand
    export REGISTRY=registry.example.internal/        # empty if you build on the server
    deploy/deploy.sh dev  <tag>
    deploy/deploy.sh uat  <tag>
    UAT_APPROVED_TAG=<tag> deploy/deploy.sh prod <tag>

To build on the server instead of pulling from a registry:
`IMAGE_TAG=<tag> docker compose --env-file deploy/env/dev.env -f deploy/compose.yml -f deploy/compose.dev.yml build`

`Jenkinsfile` runs the same script, with an approval before UAT and another before production.

## Verifying many users in dev
Register with any email address. Open the mail catcher (port 8025) to read each six-digit code.
Demo data, **dev only** (it creates accounts with a published password):
`docker compose ... exec api python -m app.seed`. Never run it on UAT or production.

## Rollback
Deploy the previous tag. The database is not rolled back: a newer schema is accepted by the API.
If a migration itself is at fault, stop the API and restore the dump that `deploy.sh` wrote:
`pg_restore -U finedge -d finedge --clean --if-exists < file.dump` (inside the `db` container).

## UAT sign-off checklist
- [ ] Register, receive the email from the real mail server, verify, sign in
- [ ] Add cards in two countries; each shows its own currency
- [ ] Upload a CSV and a password-protected PDF from each bank you support; compare charges, regular
      payments and limit with the paper statement
- [ ] One user cannot open another user's card or statement
- [ ] Restore a backup onto a spare database
- [ ] Load test on PostgreSQL

## Before production
Not yet in place: multi-factor sign-in, password reset, encryption of the database disk and backups,
off-server backup copies, monitoring and alerting, a penetration test, and legal review of storing
statement data for each country you serve.
