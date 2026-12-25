# Deploying Mooni (FastAPI) on Render or Railway

The app needs one web service (Uvicorn) and one PostgreSQL 16 database.
`DATABASE_URL` in the `postgres://…` form given by the hosting is accepted: the app switches it to
`postgresql+psycopg://…` itself.

## Environment variables

| Variable | Value |
| --- | --- |
| `SECRET_KEY` | long random string (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `DATABASE_URL` | from the hosting's PostgreSQL |
| `TIME_ZONE` | `Asia/Dushanbe` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` |
| `RESET_AFTER_DAYS` | `7` |
| `COOKIE_SECURE` | `true` (the site is served over HTTPS) |

## Render

1. New → PostgreSQL (version 16). Copy its *Internal Database URL*.
2. New → Web Service from the repository. Runtime: Python 3.13.
   - Build command: `pip install -r requirements-fastapi.txt`
   - Pre-deploy command: `alembic upgrade head && python -m scripts.seed_demo`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"`
3. Add the environment variables above (`DATABASE_URL` = the internal URL).
4. Optional: a persistent disk mounted at `/opt/render/project/src/media` for avatars.

## Railway

1. New project → add PostgreSQL; add a service from the repository.
2. Variables: the table above; `DATABASE_URL` = `${{Postgres.DATABASE_URL}}`.
3. Settings → Deploy:
   - Build: `pip install -r requirements-fastapi.txt`
   - Pre-deploy: `alembic upgrade head && python -m scripts.seed_demo`
   - Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"`
4. Add a volume at `/app/media` to keep uploaded avatars between deploys.

## After the first deploy

- Create an admin: `python -m scripts.create_admin --username admin --email you@example.com` (Render Shell /
  Railway "Run command").
- `seed_demo` is safe to run again; it re-creates only the `demo` user (dates around today).
- Fonts are not in git: upload them into `app/static/fonts/` or keep the fallbacks.

The existing `Dockerfile`, `docker-compose.yml` and `DEPLOY.md` belong to the old Django app and are unchanged.
