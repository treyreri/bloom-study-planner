# Mooni — study planner (FastAPI)

Graduation project: a study planner where each month grows its own pixel flower.
Spec: `Bloom_TZ_v4.3.md`. Progress log and decisions: `docs/PROGRESS.md`.

> This file is temporary: it becomes `README.md` after the old Django code is removed.

## Stack

FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 · PostgreSQL 16 (psycopg 3) · PyJWT + pwdlib (bcrypt) ·
Jinja2 + vanilla JS modules · Chart.js (CDN) · SQLAdmin · pytest · ruff.

## Run locally (Windows, cmd)

```bat
docker compose -f docker-compose.dev.yml up -d
py -3.13 -m venv .venv
.venv\Scripts\pip install -r requirements-fastapi.txt
copy .env.example .env            &rem then set SECRET_KEY
.venv\Scripts\alembic upgrade head
.venv\Scripts\python -m scripts.seed_demo
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

Open http://127.0.0.1:8000/ and log in as **demo / bloom-demo-2026**.
PostgreSQL runs in Docker on port 5437 with two databases: `bloom_dev` and `bloom_test`.

Admin user: `.venv\Scripts\python -m scripts.create_admin --username admin --email admin@example.com`,
then http://127.0.0.1:8000/admin.

## Pages

| URL | Page |
| --- | --- |
| `/` | Landing |
| `/login/`, `/register/` | Sign in / sign up |
| `/today/` | Dashboard: quote, today's tasks, deadline, habits, flower, timer stats |
| `/month/` | Month plan, calendar, flower of the month, tasks of a day |
| `/tasks/` | To-do list with views and filters |
| `/study/` | Subjects, deadlines, schedule |
| `/habits/` | Habit grid with streaks |
| `/focus/` | Study timer and statistics |
| `/diary/` | Weekly reflections |
| `/garden/` | Collection of monthly bouquets |
| `/profile/` | Name, avatar, accent colour, semester goal |
| `/docs` | Swagger UI (Authorize with username/password) |

## Checks

```bat
.venv\Scripts\pytest
.venv\Scripts\ruff check .
.venv\Scripts\python -m scripts.check_migrations
```

Tests use the separate `bloom_test` database. The migration check (downgrade base → upgrade head →
check) runs on the throwaway `bloom_migrate_check` database, never on `bloom_dev`.

## Assets

- Pixel art (flowers, penguin, cursor, favicon) is generated: `.venv\Scripts\python -m scripts.build_sprites`.
- Section icons are the original 24×24 pixel icons (`app/static/img/pixel-icons/`).
- Fonts: put `Nexa_Bold.otf`, `Sibila.otf`, `HarmfulCreator-Regular.ttf` into `app/static/fonts/`.
  Without them the pages use Comfortaa, Georgia and Nunito.

## Project layout

```
app/
  core/        settings, database, security, dependencies, templates
  models/      SQLAlchemy models
  schemas/     Pydantic schemas
  services/    business logic
  routers/api  REST API (/api/v1)
  routers/web  HTML pages
  templates/   Jinja2
  static/      css, js, img, fonts
alembic/       migrations
scripts/       seed_demo.py + demo.json, create_admin.py, build_sprites.py
tests/         pytest
```
