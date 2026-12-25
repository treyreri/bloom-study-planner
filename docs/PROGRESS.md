# Mooni (formerly Bloom) FastAPI rewrite: progress log

Spec: `Bloom_TZ_v4.3.md` (repo root). Plan: `docs/MIGRATION_PLAN.md`.
Checks after every stage: `pytest`, `ruff check .`, `alembic downgrade base && alembic upgrade head && alembic check`,
uvicorn smoke test on port 8000.

## Stage 1: skeleton, auth (done)
- `docker-compose.dev.yml` (postgres:16 on host port **5437**; 5432/5433 were taken), `requirements-fastapi.txt`, `.venv`.
- `app/core/` (config, database, security, deps), User + Profile, Alembic, SQLAdmin, `/auth/*`, `/profile`.
- Decision: email is required; password rules are ported from Django (min 8, not all digits, not similar to username/email).
- Decision: `COOKIE_SECURE` setting (default False) for HTTPS.
- Decision: `Profile.display_name` is an extra field (§3.1 name).

## Stage 2: months, tasks, study (done)
- `TIME_ZONE` setting (from `.env`, default Asia/Dushanbe); `app/core/timeutils.local_today()`.
- MonthPlan, Task, Quote, Subject, Deadline, ScheduleSlot, Season, Flower; `/months` (calendar, garden), `/tasks` (today,
  toggle, move-tomorrow, filters, 20/page), `/subjects`, `/deadlines` (+upcoming), `/schedule`, `/flowers/`.
- Reference data: `scripts/demo.json` + `scripts/seed_demo.py` (`load_reference`, safe to re-run).
- Decision: stage codes `sprout/stem/bud/bloom`; sprite paths `/static/img/flowers/<code>/<stage>.svg`.
- Decision: extra `GET /tasks/{id}`; `date_from/date_to/overdue` task filters (§3.3 week / overdue); unique subject name per user.
- Tests: §7 1 (partial), 3, 4, 7, 16–19.

## Stage 3: habits, study timer, reflections, dashboard (done)
- Models: Habit, HabitCheck, PomodoroSession, WeeklyReflection (+ `next_week_plan`). Migration `habits pomodoro reflections`.
- API: `/habits` (CRUD, `/check` toggles a day, `/streak`), `/pomodoro` (list, create, `/stats?period=week|month`),
  `/reflections` (CRUD, one per week → 409), `/dashboard`.
- Streak: one SQL query with the "islands" technique (`date - row_number()`), today or yesterday ends the run (§5.10).
- Stats: `func.sum` + `GROUP BY`, days computed in TIME_ZONE by PostgreSQL (`timezone(TZ, started_at)`).
- Bouquet fixing: one shared `garden.lock_finished_months()` is called from `/months/`, `/months/{id}/garden` and `/dashboard`.
- Decision: `GET /habits/?year=&month=` returns `checks` (dates) for the habits grid, plus `streak` and `checked_today`.
- Decision: `POST /habits/{id}/check` takes an optional `{"date"}` (past days in the grid); future days → 400.
- Decision: `POST /pomodoro/` saves a finished session; `started_at` defaults to now − duration.
- Decision: reflection `week_start` must be a Monday (422 otherwise).
- Decision: tests empty tables with DELETE (TRUNCATE was slow on Docker for Windows) and use cheap bcrypt (rounds=4).
- Tests: §7 test 8, plus pomodoro stats/time zone, reflections, dashboard, access for habits/reflections/pomodoro. 162 passing.
- Spec: 3.5, 3.7, 3.15 (reflection form), 3.23 (without stage 7–10 blocks), 5.4 (habits), 5.5 (pomodoro), 5.6 (reflections), 5.8 (`/dashboard`).

## Stage 4: frontend foundation, Today + Tasks (done)
- `scripts/build_sprites.py` generates all v4.3 pixel art from ASCII maps (re-runnable, no dependencies):
  8 flowers × 4 stages (32×32, shared pot; sprout/stem shared, bud and bloom unique per flower), `flowers/sprite.svg`
  (symbols `flower-<code>-<stage>` + `flower-<code>-head` for priority badges), penguin, gamepad, cursor PNGs
  (arrow + heart pointer), pixel-sakura favicon. No black, only §6.3/6.7 palette colours.
- Decision: original section icons kept instead of spec *-vivid icons. `frontend/src/img/pixel-icons/*` and `hearts/*`
  are copied unchanged to `app/static/img/` (nav, bottom menu, tabs, page headers, landing cards). Mapping as in
  AppLayout: today=house, month=calendar, tasks=tasks, study=books, habits=can, focus=tomato, diary=journal,
  garden=garden, profile=bow, «Ещё»=bloom, logout=back.
- Decision: new 24×24 icons in the original-icon palette for sections without one: braindump, wishlist, goals, valley
  (`app/static/img/pixel/`). The vivid icon set from §6.6 is not drawn.
- Decision: `lotus.svg` stays only as the meditation habit icon (an original icon, not a flower of the garden).
- `app/static/css/bloom.css`: the old stylesheet with §6.3/6.7 tokens, font variables with fallbacks, pixel cursor,
  sprite sizes, 4-step growth animation, `prefers-reduced-motion`.
- Fonts (superseded, see «Final cleanup»): `@font-face` + preload were emitted only for files present in
  `app/static/fonts/`; otherwise Comfortaa / Georgia / Nunito (Google Fonts) were used.
- Web layer: `app/core/templates.py`, `require_user_page` → 303 to `/login/?next=` (only local paths allowed),
  `app/routers/web/pages.py`; templates `base.html`, `app.html` (sidebar + bottom bar 4 + «Ещё»), `macros/pixel.html`.
- JS modules (`app/static/js/`): `api.js` (cookie + `X-CSRF-Token`, 401 → login), `ui.js` (toast, confetti, heart
  checkbox, flower block, Russian dates/plurals, priority badges with sakura/blossom/cosmos heads), `tasks.js`,
  `today.js`, `tasks-page.js`, `auth.js`, `layout.js`.
- Pages: `/` (simple; full landing in stage 6), `/login/`, `/register/`, `/today/`, `/tasks/`.
- Decision: UI texts rewritten neutrally (§6.8): no gendered or informal forms; the timer button reads «Запустить таймер»,
  the nav item is «Фокус», the timer «Учебный таймер».
- Decision: `/today/` uses the server's "today" (`body[data-today]`, TIME_ZONE), not the browser date.
- Tests: page redirects/cookie access, open-redirect guard, nav icons, no «Помодоро» in UI, sprites exist per
  flower/stage, palette without black, original icons byte-identical. 222 passing.
- Spec: 6.1, 6.2 (layout), 6.3, 6.4 (partly), 6.6 (flowers, penguin), 6.7, 6.8, 3.3/3.23 UI.

## Decision: product renamed to Mooni
- User-facing branding only: wordmark in sidebar/auth/landing, `<title>` («… · Mooni»), landing and login texts,
  favicon/logo alt text («Логотип Mooni»), SQLAdmin title, OpenAPI title (`Mooni API`), quote author, tab title of
  the timer, README headings (written in stage 6).
- Unchanged technical names: Python packages and modules, `bloom_dev` / `bloom_test`, docker services and
  containers (`bloom-dev`), file paths (`bloom.css`), env vars, CSS classes, the repo folder.
- `seed_demo` now also updates the author of existing quotes, so the «Bloom» author is renamed on re-run.

## Stage 5: Month + garden, Study, Habits, Focus, Diary, Profile pages (done)
- Pages: `/month/` (calendar with pixel hearts, plan with 3 focus goals and flower choice, flower of the month, tasks
  of the selected day), `/garden/` «Мой сад» (one card per month: flower at its stage, bouquet kept for ended
  months, summary per stage), `/study/` (tabs: subjects, deadlines, schedule Mon–Sat), `/habits/` (month grid of heart
  checkboxes, streak, archive, delete), `/focus/` (tab «Учебный таймер»: ring timer, work/break, demo mode,
  stats with Chart.js doughnut from CDN, last sessions), `/diary/` (tab «Итоги недели», mood1–5 original icons),
  `/profile/` (display name, avatar, accent colour with live preview, semester goal).
- Original icons reused: habit icons (same emoji → icon mapping as the old `pixels.js`), mood1–5, calendar, clock,
  edit, archive, close, fire, goal, tea, watering, left/right.
- Decision: `/profile/` page added (§3.1 profile settings need a screen; old app had one).
- Decision: `/garden/` loads `/months/{id}/garden` per month (no API change); fine for a few dozen months.
- Decision: the doughnut has a fixed 260×260 canvas (`responsive: false`): Chart.js auto-sizing measured the
  just-shown wrapper as 0 px.
- Decision: `/static/js/` and `/static/css/` are served with `Cache-Control: no-cache` (ETag revalidation), because
  ES modules import each other without a version parameter; `?v=` now follows the newest CSS/JS file.
- Decision: the Focus page shows only the «Учебный таймер» tab now; the Focus Mode tab comes with stage 8.
- The demo user from stage 6 was pulled forward to check pages with real data (see stage 6).
- Checked in headless Edge (CDP script, not part of the repo): every page loads without JS errors at 1280 px and
  390 px; toggling a task in the browser goes through cookie + CSRF.
- Tests: all app pages redirect/open, active nav item, mood icons, gamepad on break, profile accent, neutral texts,
  Mooni branding, no-cache for JS.
- Spec: 3.1 (profile UI), 3.2, 3.4, 3.5, 3.7 (UI), 3.9 (garden UI), 3.15 (form), 6.2, 6.5, 6.6 (moods, flowers).

## Stage 6: landing, animations, mobile, penguin, demo data, docs (done)
- Landing `/` per §6.2.1: header, first screen (plate, 128 px logo, «Начать цвести», penguin with a speech bubble,
  floating pixel flowers and hearts), growth stages 128 px, 6 module cards (original icons, `goals` new icon),
  garden scene with demo bouquets and season flower, table of all 8 flowers × 4 stages, «Без наказаний», footer.
- Decision: landing sections 5 (worlds tabs, decorations, Garden Progress counters) and 7 (Starlight Valley) are
  left out until stages 9 and 10; section 5 shows the season, a demo bouquet scene and the penguin.
- Animations: floating flowers, penguin bob in empty states and on the break screen, task fade-in, card hover,
  4-frame sakura loading indicator (§6.4 item 8), confetti with flower heads (§6.4 item 9); all off with
  `prefers-reduced-motion`.
- Mobile: bottom menu (4 + «Ещё»), landing cards and stages in one column, flower table rows wrap stages under the
  name; checked at 390 px without horizontal scrolling.
- 404 page with the penguin for HTML paths; API/static/admin errors unchanged (JSON).
- `scripts/seed_demo.py` + `demo.json`: demo user `demo` / `bloom-demo-2026` («Алиса»): 4 subjects, schedule,
  5 deadlines, 3 ended months (bouquets: букет, бутон, стебель) + current month, 4 tasks today, 3 habits (7-day
  water streak), timer sessions for 10 days, 3 reflections. Re-running re-creates only the demo user; a real
  user called `demo` (other email) is never deleted.
- Decision (until the final cleanup): README for the new app was `docs/README_FASTAPI.md` (README.md collided);
  deploy notes in `docs/DEPLOY_FASTAPI.md`. Now `README.md` and `DEPLOY.md`.
- Decision: `postgres://` URLs from hosting are rewritten to `postgresql+psycopg://` in settings.
- Tests: landing sections, 404 HTML vs API JSON, seed idempotency and safety, URL normalisation. 264 passing.
- Spec: 6.2.1, 6.4 (loading, confetti), 6.5/6.6 (penguin, gamepad), §7 demo data, §9 stage 6.

## Stage 7: journal + photos, on this day, Brain Dump, Wishlist (done)
- Models + migration `5b8901ac8ce0`: Tag, JournalEntry (mood 1–5 optional), journal_entry_tags, JournalPhoto,
  BrainDumpItem, WishItem. API: `/journal/` (search over title/text/tags, filters tag/year/month/mood),
  `/journal/archive`, `/journal/on-this-day`, `/journal/{id}/related`, `/journal/{id}/photos`, `/tags/`,
  `/braindump/` + `/braindump/{id}/convert` (task / idea / journal; goal in stage 8), `/wishlist/` + `/done`.
- Pages: Дневник gets tabs «Записи · Итоги недели · Архив · В этот день»; `/diary/entry/<id>/` (text, photos,
  tags → filtered list, edit, delete, related memories; someone else's entry → 404 page); `/braindump/`;
  `/wishlist/`. Today shows «В этот день» only when entries exist.
- Decision: `services/events.py` is the hook point (`emit(db, user, event)`); task/habit/pomodoro/reflection/
  journal already emit; achievements (stage 9) and ActivityDay (stage 10) subscribe to it.
- Decision: at most 10 photos per entry; JPEG/PNG/WebP up to MAX_UPLOAD_BYTES, checked by content, not extension.
- Decision: Wishlist statuses are `active` / `done` (§4 gives no list); `done_at` is set and cleared with the status.
  `POST /wishlist/{id}/image` is an extra endpoint for the optional image (§3.21 mentions an image, §5 no route).
- Decision: Brain Dump and Wishlist are a secondary nav group under the main sections (desktop) and in «Ещё»
  (mobile), with new pixel icons in the style of the original set.
- Demo: 4 journal entries (one on this date a year ago), 3 Brain Dump notes, 4 wishes (one done).
- Tests §7: 6 (bad photo), 12 (Brain Dump → task/idea/journal), 14 (on this day), 15 (search), plus access
  (404 for other users' entries, photos, tags, notes, wishes). 326 passing.
- Spec: 3.16, 3.17, 3.20, 3.21, 4, 5 (journal/tags/braindump/wishlist), 6.2 (pages), §7 tests 6/12/14/15.

## Stage 8: Goal Journey, routines, Focus Mode, Weekly Review, Gentle Reset (done)
- Migration `c9625ad9b120`: Goal, Milestone, Task.milestone_id (SET NULL), Routine, RoutineStep, RoutineRun,
  routine_run_steps, FocusSession. API: `/goals/` + `/goals/{id}/journey`, `/milestones/` (ownership through the
  goal), `/tasks/?milestone_id=`, `/routines/` with nested steps + `/steps/{id}/check` + `/to-tasks`,
  `/focus-sessions/` + `/pause` + `/finish` + `/stats`, `/review`, `/reset`, `/reset/tasks`.
- Pages: `/goals/`, `/goals/<id>/` (path of milestones: sprout → bud → bloom, tasks of a milestone, notes),
  `/routines/` (sakura / `moon-star` icons, new 32×32 sprite), Фокус tab «Режим концентрации», `/review/`
  (linked from Дневник), `/reset/` wizard with the penguin; Today shows the Gentle Reset offer after a break.
- Decision: milestone progress = done linked tasks / linked tasks (no tasks → 100 % if done, else 0 %);
  goal progress = average milestone progress (so it also follows the tasks, §7 test 11).
- Decision: Goal.status values are `active` / `done` (§4 names no list). Goal done emits a `goal` event
  (not an activity event) for achievements in stage 9.
- Decision: FocusSession.task_id is required on create but SET NULL on task deletion, so time stays in stats.
- Decision (spec gap): `last_active_at` is refreshed on every request, so after a break it is left unchanged
  until the wizard is finished or skipped; extra endpoint `POST /reset/dismiss` does that. No new column.
- Decision: unchecking a routine step does not remove the habit check it created (the habit may have been
  checked on its own); a PATCH with `steps` replaces the list, keeping unchanged steps and today's marks.
- Decision: Goals and Рутины join Brain Dump and Wishlist in the secondary nav group / «Ещё».
- Demo: goal «Закрыть сессию без долгов» with 3 milestones and linked tasks, morning (sakura) and evening
  (moon-star) routines linked to habits, 3 Focus Mode sessions.
- Tests §7: 4 (milestone), 9, 10, 11, 12 (goal type), 13 (bouquets kept); access 404 for goals, milestones,
  routines, steps, focus sessions, reset tasks. 383 passing.
- Spec: 3.6, 3.8, 3.15, 3.19, 3.20 (goal), 3.22, 3.23 (reset offer), 5.2/5.4/5.5/5.6/5.8, 6.2, 6.5 (moon-star).

## Stage 9: worlds, decor, Memory Corner, seasons, achievements, Garden Progress (done)
- Migration `85779e852cf0`: Decor, SeasonCollection + season_collection_decors, GardenWorld + world_flowers,
  UserWorld, UserDecor (pos in percent), MemoryLink, Achievement, UserAchievement. API: `/worlds/`,
  `/worlds/{id}` (closed → 403), `/decor/inventory`, `/decor/{id}/place|remove|memories`, `/garden/progress`
  (func.count + GROUP BY), `/seasons/current`, `/achievements/`.
- `services/achievements.py` is registered on the event hook: after each action it gives achievements whose
  rule is met (+ reward decor in the inventory) and opens worlds. Also checked when the garden, dashboard or
  achievements are shown, because bouquets of ended months are fixed lazily. The client cannot award anything.
- Pages: Мой сад tabs «Букеты · Миры · Memory Corner · Garden Progress» (world scenes per theme and season,
  drag-and-drop with pointer events + arrow keys, positions saved with fetch; closed worlds as a grey
  silhouette with the condition), `/garden/inventory/`, `/achievements/`, achievements block in the profile.
- Landing section 5 completed: world tabs from the reference table with conditions, scene with bouquets,
  moon-star / pearl-shell / penguin, Garden Progress counters and the bouquet collection (marked as demo).
- Sprites: water-lily, pearl-shell, gummy-bear, dolphin (jumps on click), opal-shell, star-jar, crystal-heart
  (32×32, palette only, drawn from shapes in `scripts/decor_sprites.py`).
- Decision: rules are JSON `{"metric": name, "count": N}` or `{"event": "comeback"}`; an empty world rule means
  open from the start. Metrics: bouquets, full_bouquets, journal_entries, achievements, milestones_done,
  goals_done, pomodoro_sessions, wishes, habit_streak, evening_routines (stage 10 adds valley metrics).
- Decision: the comeback achievement («Возвращение», penguin decor) is given when the Gentle Reset wizard is
  finished or skipped after a real break; seasonal achievements («Зимний букет») only in their season.
- Decision: GardenWorld has no `code` in §4; `theme` (unique) identifies a world. Placement in a closed world
  → 403, someone else's / missing inventory item → 404 (§7 test 5).
- Decision: Memory Corner holds only decor of kind `memory` (pearl-shell, opal-shell); photo frames and
  Memory Tree from §3.18 have no sprite in §6.5, so they are not in the reference data.
- Demo: 10 journal entries → «10 записей» + pearl-shell with 2 memories; 7 achievements in total; Мой сад,
  Сакуровая аллея and Жемчужная лагуна open, Лунный сад closed (1 of 3 milestones); 3 decorations placed.
- Tests: §7 test 5, 13 (decor/achievements part), awards once, seasons, Memory Corner, progress counters,
  access 404/401. 417 passing.
- Spec: 3.10–3.14, 3.18, 4 (garden/achievements), 5.7, 6.2 (garden pages), 6.2.1 section 5, 6.5.

## Stage 10: ActivityDay, activity streak, Starlight Valley (done)
Spec: 3.24, 4, 5.9, 5.10, 6.2 (`/valley/`, `/valley/<id>/`), 6.2.1 section 7, 6.7, §7 tests 20–25.
- Models `ActivityDay`, `GameWorld`, `Territory`, `UserTerritory`, `WorldObject`, `UserWorldObject`;
  `UserDecor.territory_id` with check "world or territory, not both". Migration `71d7906d32d9`.
- `services/activity.py`: `record()` = INSERT … ON CONFLICT DO NOTHING (one row per user and date,
  only `events.ACTIVITY_EVENTS`); streak and best streak in one SQL query (islands of dates).
- `services/valley.py`: JSON rules (`RULES["activity_streak"]`), `check_unlocks` right after
  `record` (registered first in `events`), map with silhouettes / threshold / days left / aria-label,
  territory detail without unfound hidden objects, `explore` by coordinates (`hit_radius`),
  `interact` (creature reply, interactive state saved), rewards from the server only.
  Hooks: decor placement on territories (403 when closed), Garden Progress territories/secrets,
  achievement metrics `activity_streak`, `secrets_found`.
- API: `/activity/streak`, `/game-worlds/`, `/game-worlds/{id}`, `/territories/{id}`,
  `.../explore`, `.../objects/{object_id}/interact`; dashboard `streak` block.
- Pages: `/valley/` (streak with star jar, days of the month, sky map, dashed silhouettes,
  celebration with star confetti once per territory via localStorage), `/valley/<id>/` (scene,
  click-to-explore, creatures, interactive objects, decor spots, drag-and-drop decor, inventory),
  closed territory page answers 403 with the hint; Today streak block; nav «Ещё» → Starlight Valley;
  landing section 7 (47-day demo counter, 2 open territories on `--sky`, 3 dashed with threshold).
  CSS: twinkle, waterfall `steps()`, island bob; all off under `prefers-reduced-motion`.
- Demo: 47 activity days up to today → First Arrival and Whispering Garden open, observatory
  «Ещё 13 дней»; secret in Whispering Garden not found yet.
- Tests: `tests/test_valley.py` (20–25, 33 tests), page tests, valley sprite tests.
- Decision: star jar is the reward of the achievement «Первый секрет» (first secret anywhere,
  spec 6.5); the crystal heart is the reward of the hidden secret in Hidden Sanctuary (3.24.3,
  reachable at 90 days). New achievements: first-secret, streak-30, streak-90 (no decor).
- Decision: a closed territory page returns 403 with the supportive hint (not a redirect), like the API.
- Decision: decor spots (`decor_spot`) are markers on the scene; «Поставить» puts a decoration on
  the spot, any position is allowed after that.
- Decision: the landing counter is fixed at 47 (demo); territories shown open are those with a
  threshold ≤ 47, read from the reference table.

## Declutter of /today/ (user request, 2026-12-25)
- Removed from /today/: «Дни подряд» (streak), «В этот день», the timer stats card (min today / week).
  The «Запустить таймер» button at the top stays. Streak stays on /valley/, «В этот день» as the
  diary tab, minutes on /focus/. API `/dashboard` is unchanged (fields simply not shown).
- Deadline card on /today/: one line, «<title> · сегодня / завтра / через N дней».
- Decision (user): this overrides spec 6.2 «из блока streak на дашборде» — Starlight Valley is
  reached from the garden page and from «Ещё» / the sidebar.
- Explanatory subtitles and long helper texts: listed for the user, nothing removed until OK.

## Heart checkbox colour (user request)
- The filled checkbox heart uses `--accent` (#FF0080) instead of `--accent-dark` (#A8002E), spec 6.3
  «залитое --accent ♥»; this differs from the old React UI on purpose. Pulse and 0.5 opacity kept.

## Parity with the old React UI (done, see docs/PARITY.md)
- User decisions: old fonts (Patrick Hand / Neucha / Quicksand), old wording (locales/ru.json, English
  page titles, «Помодоро»), old landing first + spec 6.2.1 sections below in the old style,
  logo = old pink heart + «Mooni». Notification bell and RU/EN switch are back.
- Subtitles removed by the user (do NOT restore): see the list in docs/PARITY.md.
  Kept: Today Gentle Reset text, month heart legend, diary photo limits, garden decor hint, /reset/,
  valley «День засчитывается…» + click hint, register username rule, landing lead + demo note, 404.
- i18n: `lang` cookie (default ru) read by a middleware into a ContextVar; `t()` / `tm()` / `ref()` in
  Jinja, `t()` / `tNodes()` in JS; locales in `app/static/locales/{ru,en}.json` (old keys reused).
  Reference data (flowers, decor, worlds, achievements, valley) is stored in Russian and translated on
  output: `RefStr` (pydantic AfterValidator) on response fields -> `refText` / `refPatterns` in en.json.
  Server error details -> `serverErrors` / `serverErrorPatterns`. Tests: tests/test_i18n.py.
- Restored: Study as one page with teacher / room and edit; diary notebook paper with mood + edit /
  delete, reflections as the default diary tab; `DELETE /api/v1/pomodoro/{id}` (owner-only); profile
  card of the old UI plus the «Аккаунт» panel (it came from the stage-5 FastAPI page, not the old UI; removed by mistake, restored); autofocus on login / register.
- Kept different on purpose: avatar limit 5 MB (spec), email required + login by email (spec),
  only enforced password rules listed, bright filled heart, /today/ declutter.

## Migration check (user rule)
- Never run `alembic downgrade base` / `upgrade head` / `check` against `bloom_dev`: it drops all
  tables (it wiped the user's data on 2026-12-25). Use `python -m scripts.check_migrations`, which
  runs the cycle on the throwaway `bloom_migrate_check` DB (created if missing). Do not reseed
  `bloom_dev` unless the user asks.

## Final cleanup (user OK, 2026-12-25)
- Removed: the Django apps (accounts, api, config, diary, focus, habits, planner, study), `frontend/`,
  `nginx/`, `manage.py`, the old `Dockerfile`, `docker-compose.yml`, `DEPLOY.md`, `requirements*.txt`,
  `.github/workflows/docker.yml`. The original pixel icons and hearts live only in `app/static/img/`
  (`build_sprites` no longer copies them; a test checks 45 icons + 3 hearts).
- Root names: `docker-compose.yml` (local PostgreSQL), `requirements.txt`, `README.md`, `DEPLOY.md`.
- Fonts (user decision): Patrick Hand, Neucha and Quicksand (Google Fonts, OFL) are official; the spec
  fonts Nexa / Sibila / Harmful Creator are not used and not expected.
- PostgreSQL 19 (user decision, overrides spec «16»; the spec text is updated): local compose uses the
  `pgdata19` volume mounted at `/var/lib/postgresql` (18+ layout). bloom_dev was dumped from 16 and
  restored (1 user, 114 tasks, same Alembic revision). The old `bloom-dev_pgdata` volume is left untouched.
- Dependencies pinned to the latest stable releases in `requirements.txt` and `[project]` of
  `pyproject.toml` (`tests/test_requirements.py` keeps them equal). New ruff: PEP 695 type parameters
  in `get_owned_or_404` / `check_related`, target py313.
- CI: `.github/workflows/ci.yml` (ruff, migration check, pytest; PostgreSQL 19 service) on every push.
- VPS: `Dockerfile` (Python 3.13, runtime deps, non-root, `alembic upgrade head` on start) and
  `docker-compose.prod.yml`. Superseded the same day by Caddy (see below).
- §3.18 sprites: `photo-frame` and `memory-tree` (scripts/decor_sprites.py).

## Caddy, memory decor rewards, cleanup (user request, 2026-12-25)
- VPS behind Caddy instead of nginx: `Caddyfile` (automatic HTTPS via Let's Encrypt for `MOONI_DOMAIN`,
  placeholder `mooni.example.com`; HSTS; `/static` from `app/static` and `/media` from the shared volume
  served by Caddy; 6 MB request limit; the rest proxied to `web:8000`). Only Caddy publishes ports
  80/443. No email in the Caddyfile: Let's Encrypt rejects example.com contacts and Caddy works without one.
  Tested locally as project `mooni-test` (domain localhost → Caddy's local CA, ports 8080/8443):
  redirect, pages, Secure cookies, static and media from Caddy (no static request reached the app),
  413 above 6 MB, seed + login; then removed (containers, volumes, images).
- Decision (user): `photo-frame` = achievement «Первое фото в дневнике» (`first-photo`, metric
  `journal_photo_entries` = entries with at least one photo, count 1; checked on the new
  `journal_photo` event after a photo upload; not an activity event); `memory-tree` = «30 записей в
  дневнике» (`journal-30`, continues journal-10 → pearl-shell and journal-20 → opal-shell). Both decors
  are `memory` kind. Decor total is 12, achievements 17.
- seed_demo: one demo diary entry («Первый день каникул») gets a generated pixel photo
  (`media/journal/demo-photo.png`, fixed name, overwritten on re-run), so the demo earns the photo frame.
  Tests now always use a temporary MEDIA_DIR (autouse fixture), seed tests included.
- Landing demo counter «4 / 10» decor → «4 / 12» (the counters are illustrative, not the demo's numbers).
- `.env`: the nine old Django variables removed (SECRET_KEY and TIME_ZONE kept). The six old screenshots
  not used by the README deleted.

## Open questions (for the user)
- Landing headline «Сад, который растёт вместе с тобой» is kept verbatim from §6.2.1 (informal «ты», not gendered).
