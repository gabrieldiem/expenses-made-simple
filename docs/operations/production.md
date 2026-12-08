# Running it in production

`docker-compose.yaml` (`make prod`) is the production shape: postgres, the api (migrates, then starts uvicorn) and nginx serving the built web app and proxying `/api`. Only nginx publishes a port. Put it behind something that terminates TLS (Caddy, a tunnel, a load balancer).

There is no deploy pipeline yet (see `BACKLOG.md`).

## Environment

Every variable is listed with its meaning in `.env.example`. The api refuses to start without:

- `POSTGRES_PASSWORD`
- `SESSION_SECRET` and `ENCRYPTION_SECRET`: 32+ characters each, and different (`openssl rand -hex 32`).

And in production it also needs, to be usable:

- `PUBLIC_URL`: where browsers reach the app, with no trailing slash.
- `COOKIE_SECURE=true` behind HTTPS (the compose file defaults to it).
- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`: the only way to sign in in production. The OAuth client's authorized redirect URI is `<PUBLIC_URL>/api/auth/google/callback`.
- `ALLOWED_EMAILS`: who can create an account. Leave it empty only if anyone with a Google account may use the server.
- `ANTHROPIC_API_KEY` (optional): a key for people who don't bring their own. Set `ALLOWED_EMAILS` with it.

`DEV_LOGIN_ENABLED` must not be set: the api won't start with it in production.

## Secrets

- Rotating `SESSION_SECRET` signs everyone out.
- Rotating `ENCRYPTION_SECRET` makes every saved AI key unreadable; Settings asks each person to paste theirs again. Nothing else is lost.

## Backups

Postgres holds everything, including uploaded statements until they're read. Back up the `postgres_data` volume (`pg_dump` from the container). Statements are dropped once read and unfinished imports after 30 days, so backups mostly hold purchases, merchants and settings.

## Rollback

Migrations are written so the previous image runs on the new schema (`apps/api/CLAUDE.md`). To roll back, start the previous images against the same database; the api logs that the database is ahead and runs.
