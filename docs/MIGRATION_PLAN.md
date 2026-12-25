# Bloom: migration plan Django → FastAPI (spec v4.3)

Source of truth: `Bloom_TZ_v4.3.md` (repo root). The FastAPI project is built alongside the Django code
in `app/`, `alembic/`, `scripts/`, `tests/` (spec §8). Old code is removed only after approval.

## Audit summary

- **Backend (Django 6 + DRF):** accounts, planner, study, habits, focus, diary, api. ~2.9k lines of Python,
  ~1k lines of tests.
- **Frontend:** a React 19 + Vite SPA (`frontend/`), not Django templates. It uses react-router,
  react-i18next (RU/EN) and react-chartjs-2, and keeps the JWT in localStorage.
- **Database:** SQLite in development (no `db.sqlite3` locally, so there is no local data) and PostgreSQL 16
  in the medhub production compose stack.
- **Fonts:** none in the repo.
- **Sprites:** generic 16 px pixel icons and hearts only.

## A. Modules (spec §3)

| Spec module | Exists in Django (files) | Port as-is | Build new | Changes v4.1–v4.3 |
|---|---|---|---|---|
| 3.1 Account | `accounts/models.py`, `serializers.py`, `views.py`, `signals.py` | register validation (password match, unique email/username), Profile fields (avatar, accent_color pink/lavender/peach, semester_goal) | own `User` table (email, username, hashed_password, is_admin, created_at); `Profile.last_active_at`; JWT in HttpOnly cookie + Bearer; login via `OAuth2PasswordRequestForm`; CSRF double-submit; no refresh tokens | — |
| 3.2 Month plan | `planner/models.py` (MonthPlan), `services.py`, `views.py`, `management/commands/close_months.py` | unique(user, year, month); month 1–12; ≤3 focus_goals; calendar aggregation; default title; locking finished months | `flower_id` FK; default = season flower; `/months/{id}/garden` returns `flower` + `sprite` | flower set v4.2/v4.3 |
| 3.3 Tasks | `planner/models.py` (Task), `filters.py`, `views.py` | toggle (done_at), move-tomorrow, `/tasks/today`, filters, priority-rank ordering, title search, 20 per page | `milestone_id` (stage 8); response `{items, total, page, pages}` | high priority = `cosmos` |
| 3.4 Study | `study/*` | Subject, Deadline, ScheduleSlot, upcoming deadlines | days left in `/deadlines/upcoming` | — |
| 3.5 Habits | `habits/models.py`, `services.py`, `views.py` | check toggle, streak rule (today or yesterday) | — | — |
| 3.6 Routines | — | — | everything (stage 8) | `moon-star` icon |
| 3.7 Study timer | `focus/models.py` (PomodoroSession), `views.py` (stats) | model, stats by subject and by day | — | UI name «Учебный таймер»; code keeps `pomodoro` |
| 3.8 Focus Mode | — | — | everything (stage 8) | — |
| 3.9 Garden and bouquets | `planner/services.py` (stage logic) | thresholds 0/25/50/80, locking finished months | `Flower` table; 8 flowers × 4 sprites; bouquet keeps its flower | no `lotus`/`lily-dark`; v4.3 32×32 stages |
| 3.10–3.14 Worlds, decor, seasons, achievements, progress | — | — | everything (stage 9) | orchid for winter; new decor v4.2 |
| 3.15 Reflection and weekly review | `diary/*` (WeeklyReflection) | model, one per week | `next_week_plan`; `/review` (stage 8) | «итоги недели» wording |
| 3.16–3.18 Journal, On this day, Memory Corner | — | — | everything (stages 7 and 9) | `opal-shell` |
| 3.19 Goals | — | — | everything (stage 8) | — |
| 3.20–3.21 Brain Dump, Wishlist | — | — | everything (stage 7) | — |
| 3.22 Gentle Reset | overdue tasks query in `api/views.py` (notifications) | overdue query | everything (stage 8), with the penguin | neutral texts |
| 3.23 Dashboard | `api/views.py` (DashboardStatsView) | today's tasks, next deadline, today's habits, month flower, quote of the day | On this day, Gentle Reset flag, activity streak (later stages) | «Запустить таймер» |
| 3.24 Starlight Valley | — | — | everything (stage 10 only) | v4.1 |
| Admin | `*/admin.py` | list of editable models | SQLAdmin at `/admin`, login only for `is_admin` | — |
| Demo data | `planner/management/commands/seed_demo.py`, `fixtures/demo.json` | quotes, subjects, task titles | `scripts/seed_demo.py` + `scripts/demo.json`, safe to re-run | 47-day activity streak (stage 10) |
| Dropped (not in spec) | notification bell, `/server-date`, `/quotes` endpoint, refresh tokens and blacklist, form-login, RU/EN switch | — | — | — |

## B. Frontend reuse

- **Move almost unchanged to `app/static/`:**
  - `css/bloom.css` and `bloom-extra.css`. The palette matches §6.3. The Patrick Hand and Quicksand fonts are
    replaced with the §6.3 font variables, and `--text-2`, `--text-3` and the pixel-art palette are added.
  - `img/hearts/*` and `img/pixel-icons/*`, except `lotus.svg`.
  - Russian strings from `locales/ru.json`, re-checked against §6.8.
  - Helpers from `lib/bloom.js` (toasts, confetti, dates, plurals), moved to `static/js/` without React or i18n.
- **Rework:**
  - Every JSX page becomes `templates/pages/*.html` plus `static/js/*.js`.
  - `AppLayout` becomes `base.html` with the bottom menu.
  - `api/client.js` becomes `js/api.js`: cookie auth, an `X-CSRF-Token` header, a redirect to `/login` on 401, and
    no tokens in localStorage.
  - `auth.jsx` is replaced by the server-side `require_user_page`.
  - react-chartjs-2 is replaced by Chart.js from a CDN.
  - `PixelIcon` becomes `macros/pixel.html`.
  - There are no `{% url %}`, `{% static %}` or `csrf_token` tags to rewrite, because the old frontend is not Django
    templates.
- **New:**
  - The landing page (§6.2.1).
  - Flower stage sprites: 8 flowers, with sprout and stem shared and bud and bouquet unique to each flower.
  - Vivid module icons, the penguin, decor sprites, valley sprites, cursor PNGs and a sakura favicon.
- **Fonts.** Superseded: the spec fonts (Nexa, Sibila, Harmful Creator) are not used. The official fonts
  are the old UI's Patrick Hand, Neucha and Quicksand from Google Fonts (user decision, see PROGRESS).

## C. Data

**Decision: a fresh `bloom_dev` plus `scripts/seed_demo.py`.** No data is transferred from the Django
database.

## Decisions and deviations from the spec

- `Profile.display_name` is an optional field added to the §4 model. §3.1 mentions a name, but the model has no
  field for it. The greeting falls back to `username`.
- Flower stage codes are `sprout` / `stem` / `bud` / `bloom`, matching the sprite file names. Django used
  `seedling` / `bouquet`.
- Files that collided with the Django ones had temporary names until Django was removed
  (`docker-compose.dev.yml`, `requirements-fastapi.txt`, `docs/README_FASTAPI.md`, `docs/DEPLOY_FASTAPI.md`).
  Done: they now have their root names and PostgreSQL is 19.
- The dev server runs on port 8000.
