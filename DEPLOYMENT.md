# Deploying SSB Connect on Antideploy

SSB Connect deploys as **one container** on [Antideploy](https://antideploy.com).
The root `Dockerfile` builds the React app, then runs Django (Daphne, ASGI) which serves:

| Path | Served by |
|------|-----------|
| `/api/...` | Django REST API (health check: `/api/health/`) |
| `/ws/...` | Django Channels WebSockets (chat, notifications) |
| `/admin/` | Django admin |
| `/static/...` | Django static files (WhiteNoise) |
| `/assets/...`, `/ssb-connect-logo.png` | Built React files (WhiteNoise, long cache) |
| everything else (`/feed`, `/ssb/tat`, ...) | React `index.html`, routed in the browser |

The frontend is built with `VITE_API_BASE_URL=/api`, so the app always calls the API on the
same origin. There is no CORS setup and no backend URL to keep in sync.

The container listens on `$PORT` (default `8080`). On start it runs migrations
(and `prepare_supabase_schema` when `DJANGO_SETTINGS_MODULE=config.settings.supabase`;
with `SUPABASE_COPY_FROM_DATABASE_URL=true` it also runs the one-time copy into Supabase).

## App settings

The app lives at `https://ssbconnect.antideploy.app`. Antideploy keeps its application id in
`.antideploy.json` at the repo root (no secrets; safe to commit). Deploy from the **repo root**,
not `backend/`, so the root `Dockerfile` is used.

## Environment variables (Antideploy Secrets)

Set these in Antideploy, never in the repo:

| Variable | Value |
|----------|-------|
| `SECRET_KEY` | Long random string |
| `DJANGO_SETTINGS_MODULE` | `config.settings.supabase` to use Supabase, or leave unset (`config.settings.production`) to use `DATABASE_URL` |
| `SUPABASE_DATABASE_URL` | Supabase Session pooler URL (Supabase only) |
| `DATABASE_URL` | The pre-Supabase Postgres database. With Supabase settings it is only the copy source |
| `SUPABASE_COPY_FROM_DATABASE_URL` | `true` for the deploy that moves data into Supabase; remove afterwards |
| `SEED_DEMO_DATA` | `true` to fill an empty database (no users yet) with demo users, groups, events and posts. Demo users cannot log in |
| `SUPABASE_COPY_SOURCE_URL` | Old database to copy from, when `DATABASE_URL` already points at Supabase; remove afterwards |
| `SUPABASE_COPY_REPLACE` | `true` only to empty an old test copy in Supabase before copying |
| `SUPABASE_IMPORT_MONGO`, `MONGO_URI`, `MONGO_DB_NAME` | Set for one deploy to add old MongoDB posts; remove afterwards |
| `DATABASE_SSL_REQUIRE` | `false` only if your Postgres does not accept SSL (default `true`) |
| `ALLOWED_HOSTS` | Optional. Defaults to `localhost,127.0.0.1,.antideploy.app,.fly.dev` |
| `CSRF_TRUSTED_ORIGINS` | Optional extra origins. `https://ssbconnect.antideploy.app` is built in. |
| `USE_X_FORWARDED_HOST` | `true` to build absolute URLs (API links, reset emails) from the public host instead of the internal `*.fly.dev` name |
| `REDIS_URL` | Optional. Without it, WebSockets use an in-memory layer (fine for one container) |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | Image uploads |
| `GROQ_API_KEY` | AI feedback features |
| `EMAIL_BACKEND`, `DEFAULT_FROM_EMAIL`, SMTP settings | Password reset emails |

## Check a deploy

```bash
curl https://ssbconnect.antideploy.app/api/health/   # {"status": "ok"}
curl -I https://ssbconnect.antideploy.app/feed        # 200, text/html
```

## Build the container locally

```bash
docker build -t ssbconnect .
docker run --rm -p 8080:8080 \
  -e SECRET_KEY=local-test-secret -e DATABASE_URL=postgres://... ssbconnect
```

## Database

All data, feed included, lives in Django SQL tables on Supabase PostgreSQL. See
[SUPABASE_MIGRATION.md](SUPABASE_MIGRATION.md) for the one-time move into Supabase.
