# Deploying Mooni

Mooni runs on a VPS (Ubuntu) with Docker Compose: the app (Uvicorn), PostgreSQL 19 and Caddy, which
gets and renews the HTTPS certificate on its own (spec v5.1 §7).

## Environment variables

| Variable | Value |
| --- | --- |
| `SECRET_KEY` | long random string (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `DATABASE_URL` | set by `docker-compose.prod.yml` (the `db` service) |
| `TIME_ZONE` | `Asia/Dushanbe` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` |
| `RESET_AFTER_DAYS` | `7` |
| `COOKIE_SECURE` | `true` when the site is served over HTTPS |
| `POSTGRES_PASSWORD` | database password (URL-safe, e.g. from `token_urlsafe`) |
| `MOONI_DOMAIN` | the site's domain for Caddy and its certificate (placeholder `mooni.example.com`) |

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
Backup: `docker compose -f docker-compose.prod.yml exec -T db pg_dump -U mooni -Fc mooni > mooni.dump`
and the `media` volume. Do not delete the `caddy_data` volume: it holds the certificates.

Daily backup with cron (`crontab -e` on the server; adjust the path, keeps 14 days):

```cron
30 3 * * * cd /opt/mooni && docker compose -f docker-compose.prod.yml exec -T db pg_dump -U mooni -Fc mooni > backups/mooni-$(date +\%F).dump && find backups -name 'mooni-*.dump' -mtime +14 -delete
```

Create `backups/` once (`mkdir -p /opt/mooni/backups`). `-T` is needed because cron has no TTY;
`%` must be escaped in crontab. Restore: `docker compose -f docker-compose.prod.yml exec -T db pg_restore -U mooni -d mooni --clean < backups/mooni-YYYY-MM-DD.dump`.

## After the first deploy

- `seed_demo` is safe to run again; it re-creates only the `demo` user (dates around today).
- Fonts (Patrick Hand, Neucha, Quicksand) come from Google Fonts; nothing to upload.
