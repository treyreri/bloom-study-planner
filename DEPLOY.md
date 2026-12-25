# Deploying Mooni

The app needs one web process (Uvicorn) and one PostgreSQL 19 database. Three ways are described:
a VPS with Docker and Caddy (recommended), Render and Railway.

## Environment variables

| Variable | Value |
| --- | --- |
| `SECRET_KEY` | long random string (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `DATABASE_URL` | set by `docker-compose.prod.yml` on the VPS; on Render / Railway from their PostgreSQL |
| `TIME_ZONE` | `Asia/Dushanbe` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` |
| `RESET_AFTER_DAYS` | `7` |
| `COOKIE_SECURE` | `true` when the site is served over HTTPS |
| `POSTGRES_PASSWORD` | VPS only: database password (URL-safe, e.g. from `token_urlsafe`) |
| `MOONI_DOMAIN` | VPS only: the site's domain for Caddy and its certificate (placeholder `mooni.example.com`) |

`DATABASE_URL` in the `postgres://…` form given by a hosting is accepted: the app switches it to
`postgresql+psycopg://…` itself.

## VPS with Docker and Caddy

Files:
- `Dockerfile`: Python 3.13, runtime dependencies only, non-root user; runs `alembic upgrade head`
  and then Uvicorn on every start.
- `docker-compose.prod.yml`: Caddy → app → PostgreSQL 19, volumes `pgdata`, `media`, `caddy_data`
  (certificates) and `caddy_config`. Only Caddy publishes ports (80, 443 and 443/udp for HTTP/3).
- `Caddyfile`: automatic HTTPS from Let's Encrypt for `MOONI_DOMAIN`, HTTP → HTTPS redirect, HSTS,
  `/static` from the repository (`app/static`) and `/media` from the shared volume served by Caddy
  itself, everything else proxied to the app; request bodies up to 6 MB (uploads are up to 5 MB).

1. Point the domain's DNS (A / AAAA record) to the server; open ports 80 and 443. Nothing else on the
   server may use these ports.
2. Install Docker with the Compose plugin; clone the repository.
3. Create `.env` next to `docker-compose.prod.yml`: `SECRET_KEY`, `POSTGRES_PASSWORD`, `MOONI_DOMAIN`,
   `TIME_ZONE`, `COOKIE_SECURE=true`.
4. Start: `docker compose -f docker-compose.prod.yml up -d --build`. Caddy gets the certificate on the
   first request and renews it by itself.
5. Reference data (flowers, seasons, quotes, Writing prompts) and the demo user:
   `docker compose -f docker-compose.prod.yml exec web python -m scripts.seed_demo`
6. Admin: `docker compose -f docker-compose.prod.yml exec web python -m scripts.create_admin --username admin --email you@example.com`

Update: `git pull && docker compose -f docker-compose.prod.yml up -d --build`.
Backup: `docker compose -f docker-compose.prod.yml exec db pg_dump -U mooni -Fc mooni > mooni.dump`
and the `media` volume. Do not delete the `caddy_data` volume: it holds the certificates.

## Render

1. New → PostgreSQL (version 19). Copy its *Internal Database URL*.
2. New → Web Service from the repository. Runtime: Python 3.13.
   - Build command: `pip install -r requirements.txt`
   - Pre-deploy command: `alembic upgrade head && python -m scripts.seed_demo`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"`
3. Add the environment variables above (`DATABASE_URL` = the internal URL).
4. Optional: a persistent disk mounted at `/opt/render/project/src/media` for uploads.

## Railway

1. New project → add PostgreSQL 19; add a service from the repository.
2. Variables: the table above; `DATABASE_URL` = `${{Postgres.DATABASE_URL}}`.
3. Settings → Deploy:
   - Build: `pip install -r requirements.txt`
   - Pre-deploy: `alembic upgrade head && python -m scripts.seed_demo`
   - Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"`
4. Add a volume at `/app/media` to keep uploads between deploys.

## After the first deploy

- `seed_demo` is safe to run again; it re-creates only the `demo` user (dates around today).
- Fonts (Patrick Hand, Neucha, Quicksand) come from Google Fonts; nothing to upload.
