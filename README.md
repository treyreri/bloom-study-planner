# Mooni: study planner

Graduation project: a study planner where each month grows its own pixel flower.
Spec: `Mooni_TZ_v5.1.md` (current; `Bloom_TZ_v5.0.md` and `Bloom_TZ_v4.3.md` stay for reference). Progress log and decisions: `docs/PROGRESS.md`; parity with the earlier
React version: `docs/PARITY.md`; deployment: `DEPLOY.md`.

| Landing | Today |
| --- | --- |
| ![Landing](docs/screenshots/landing.png) | ![Today](docs/screenshots/today.png) |
| **Month** | **Tasks** |
| ![Month](docs/screenshots/month.png) | ![Tasks](docs/screenshots/tasks.png) |
| **Garden** | **Study** |
| ![Garden](docs/screenshots/garden.png) | ![Study](docs/screenshots/study.png) |
| **Universities** | **Terms** |
| ![Universities](docs/screenshots/universities.png) | ![Terms](docs/screenshots/terms.png) |
| **Languages** | **Writing** |
| ![Languages](docs/screenshots/languages.png) | ![Writing](docs/screenshots/writing.png) |
| **Future Me** | **Diary** |
| ![Future Me](docs/screenshots/letters.png) | ![Diary](docs/screenshots/diary.png) |

More: [Goals](docs/screenshots/goals.png). Screenshots: 1280 px, Russian interface, demo data.

## Stack

Python 3.13 · FastAPI · SQLAlchemy 2.1 · Alembic · Pydantic v2 · PostgreSQL 19 (psycopg 3) ·
PyJWT + pwdlib (bcrypt) · Jinja2 + vanilla JS modules · Chart.js (CDN) · SQLAdmin · pytest · ruff.
All Python dependencies are pinned in `requirements.txt` and `pyproject.toml`.

## Run locally (Windows, cmd)

```bat
docker compose up -d
py -3.13 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env            &rem then set SECRET_KEY
.venv\Scripts\alembic upgrade head
.venv\Scripts\python -m scripts.seed_demo
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

Open http://127.0.0.1:8000/ and log in as **demo / bloom-demo-2026**.
API documentation: http://127.0.0.1:8000/docs (Swagger UI; «Authorize» with a username and password) and `/redoc`.
PostgreSQL 19 runs in Docker on port 5437 with two databases: `bloom_dev` and `bloom_test`.

Admin user: `.venv\Scripts\python -m scripts.create_admin --username admin --email admin@example.com`,
then http://127.0.0.1:8000/admin.

The interface is in Russian by default; the RU / EN switch in the top right corner stores the choice
in a cookie.

## Pages

| URL | Page |
| --- | --- |
| `/` | Landing |
| `/login/`, `/register/` | Sign in / sign up (username or email) |
| `/today/` | Dashboard: quote, today's tasks, nearest deadline, habits, flower of the month, notifications |
| `/month/` | Month plan, calendar with hearts, flower of the month, tasks of a day |
| `/tasks/` | To-do list with filters and search |
| `/study/` | Subjects (with things to bring), deadlines with countdown, weekly schedule |
| `/universities/` | Applications: deadlines in the university's time zone, own document checklists |
| `/schedule/bag/` | What to bring for the classes of a chosen day |
| `/terms/`, `/languages/` | Track → topic → term cards; dictionaries with examples; shared practice mode |
| `/writing/` | Texts in a learning language with prompts (EN/FR/KO set + own), autosave |
| `/letters/` | Future Me: letters to yourself, sealed until midnight of a date in a chosen time zone |
| `/habits/`, `/routines/` | Habit grid with streaks; morning / evening routines |
| `/focus/` | Pomodoro timer, concentration mode, statistics |
| `/diary/` | Weekly reflections, journal entries with photos, archive, on this day, link to Future Me |
| `/review/`, `/reset/` | Week review; Gentle Reset after a break |
| `/garden/` | «Мой сад»: monthly bouquets |
| `/braindump/`, `/wishlist/`, `/goals/` | Brain Dump, Wishlist, Goals with milestones (long-term and measurable) |
| `/profile/` | Avatar, greeting name, accent colour, semester goal, account (email, password change) |
| `/docs` | Swagger UI (Authorize with username/password) |

## Deploy

Production runs on a VPS with Docker Compose: the app, PostgreSQL 19 and Caddy (automatic HTTPS) from
`docker-compose.prod.yml`; migrations run on start. Step-by-step setup, environment variables and the
daily `pg_dump` backup are in [DEPLOY.md](DEPLOY.md).

## Checks

```bat
.venv\Scripts\ruff check .
.venv\Scripts\ruff format --check .
.venv\Scripts\python -m scripts.check_migrations
.venv\Scripts\pytest
```

Tests use the separate `bloom_test` database. The migration check (downgrade base → upgrade head →
check) runs on the throwaway `bloom_migrate_check` database, never on `bloom_dev`.
GitHub Actions (`.github/workflows/ci.yml`) runs the same checks against PostgreSQL 19 on every push.

## Project layout

```
app/
  core/        settings, database, security, dependencies, templates, i18n
  models/      SQLAlchemy models
  schemas/     Pydantic schemas
  services/    business logic
  routers/api  REST API (/api/v1)
  routers/web  HTML pages
  templates/   Jinja2
  static/      css, js, img, locales (ru / en)
alembic/       migrations
scripts/       seed_demo.py + demo.json, create_admin.py, check_migrations.py, *_sprites.py
tests/         pytest
```

## Sources & licenses

**Sprites.** All pixel art is part of this project; none is taken from third parties.
- Flowers (8 flowers × 4 stages), penguin, gamepad, moon, cursors and favicon are generated from
  code; the decoration and valley sprites of the removed game layer (spec v5.0) stay in the repo as
  static illustrations only. Generator: `python -m scripts.build_sprites` (with `scripts/decor_sprites.py` and
  `scripts/valley_sprites.py`). Output: `app/static/img/flowers/`, `img/pixel/`, `img/valley/`.
- Section icons (`app/static/img/pixel-icons/`, 24×24) and hearts (`app/static/img/hearts/`) were
  drawn for the earlier React version of this project and are kept unchanged.

**Fonts** (loaded from Google Fonts, not stored in the repository):

| Font | Used for | Author | License |
| --- | --- | --- | --- |
| [Patrick Hand](https://fonts.google.com/specimen/Patrick+Hand) | all text (Latin) | Patrick Wagesreiter | SIL Open Font License 1.1 |
| [Neucha](https://fonts.google.com/specimen/Neucha) | all text (Cyrillic) | Jovanny Lemonad | SIL Open Font License 1.1 |
| [Quicksand](https://fonts.google.com/specimen/Quicksand) | numbers, timer, counters | The Quicksand Project Authors | SIL Open Font License 1.1 |

**Libraries.** Chart.js (MIT, from a CDN) for the focus statistics; Python packages under their own
licenses, see `requirements.txt`.
