# Running it in production

`docker-compose.yaml` (`make prod`) is the production shape: postgres, the api (migrates, then starts uvicorn) and nginx serving the built web app and proxying `/api`. Only nginx publishes a port. Put it behind something that terminates TLS (Caddy, a tunnel, a load balancer).

## Deploy

It runs like gymbros: the Portainer stack `expenses` on gd-edge-br, web on `127.0.0.1:8094`, behind Caddy at https://expenses.gabrieldiem.com. The stack file is `deploy/compose.edge.yaml`.

- **A push to `main` deploys.** `.github/workflows/deploy.yml` runs the tests, builds and Trivy-scans both images, pushes them to `registry.gabrieldiem.com` tagged with the commit, starts the stack file with them on an empty database (`deploy/smoke-test.sh`, which also rehearses a rollback), then `deploy/portainer-deploy.sh` points Portainer at the commit and waits until it's healthy. If the new version doesn't come up, it puts the previous one back.
- **Roll back or redeploy:** Actions → Redeploy → Run workflow with an older commit SHA.
- **Env vars live in Portainer** (Stacks → expenses → Environment variables). A new variable also needs a `NAME: ${NAME}` line in the stack file. Don't edit the compose text in Portainer: every deploy replaces it.
- **The first deploy** is `make first-deploy` (`deploy/first-deploy-wizard.sh`): it sets up GitHub's `prod` environment, the Google OAuth client, the stack's secrets, the first images, the stack, DNS and Caddy.
- `WEB_CONCURRENCY` is fixed at 1 in the stack file: imports waiting to be added live in the worker's memory.

## Environment

Every variable is listed with its meaning in `.env.example`. The api refuses to start without:

- `POSTGRES_PASSWORD`
- `SESSION_SECRET` and `ENCRYPTION_SECRET`: 32+ characters each, and different (`openssl rand -hex 32`).

And in production it also needs, to be usable:

- `PUBLIC_URL`: where browsers reach the app, with no trailing slash.
- `COOKIE_SECURE=true` behind HTTPS (the compose file defaults to it).
- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`: the only way to sign in in production. The OAuth client's authorized redirect URI is `<PUBLIC_URL>/api/auth/google/callback`.
- `ALLOWED_EMAILS`: who can create an account. Leave it empty only if anyone with a Google account may use the server.
- `ADMIN_EMAILS`: who sees the backoffice at `/admin`: the AI spend of every account, by month, person, key, model and job. Everyone else gets a 404 there.
- `ANTHROPIC_API_KEY` (optional): a key for people who don't bring their own. Set `ALLOWED_EMAILS` with it.

`DEV_LOGIN_ENABLED` must not be set: the api won't start with it in production.

## Secrets

- Rotating `SESSION_SECRET` signs everyone out.
- Rotating `ENCRYPTION_SECRET` makes every saved AI key unreadable; Settings asks each person to paste theirs again. Nothing else is lost.

## Backups

Postgres holds everything except statements, which are read in memory and never stored. Back up the database with `pg_dump` from the postgres container (on the edge, the volume is `expenses_pgdata`). Backups hold purchases, merchants, rules and settings, with saved AI keys sealed by `ENCRYPTION_SECRET`.

## Rollback

Migrations are written so the previous image runs on the new schema (`apps/api/CLAUDE.md`). To roll back, start the previous images against the same database; the api logs that the database is ahead and runs.
