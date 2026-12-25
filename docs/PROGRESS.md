# Mooni (formerly Bloom) FastAPI rewrite: progress log

Spec: `Mooni_TZ_v5.1.md` (repo root; documents the current state). `Bloom_TZ_v5.0.md` and `Bloom_TZ_v4.3.md`
stay for reference. Plan: `docs/MIGRATION_PLAN.md`.
Checks after every stage: `pytest`, `ruff check .`, `python -m scripts.check_migrations` (throwaway DB only),
smoke test.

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

## Spec v5.0 (user request, 2026-12-25)
Our earlier decisions override v5.0 where they differ: name Mooni, fonts Patrick Hand / Neucha / Quicksand,
original section icons (no `*-vivid`), PostgreSQL 19 on 5437, TIME_ZONE Asia/Dushanbe, VPS deploy with
Caddy (not Render/Railway), bell, RU/EN, notebook diary, pink filled hearts, decluttered /today/.
The spec file came from Downloads and was copied to the repo root.

### A. Game layer removed
- Removed: garden worlds, decor + inventory, Memory Corner, achievements, season collections, activity
  streak, Starlight Valley — models, schemas, services (`events`, `achievements`, `activity`, `worlds`,
  `valley`), API routers, pages (`/garden/inventory/`, `/achievements/`, `/valley/…`), JS, CSS, locale
  sections, nav link, landing sections (world tabs, Garden Progress counters, Valley), the profile and
  review achievement blocks, seed reference data, tests. Removed routes answer 404 (tests).
- Kept: «Мой сад» bouquets on `/garden/` (only the bouquets panel; the season line came from the removed
  seasons API) and the landing scene with the penguin, moon-star and pearl-shell illustrations + the
  bouquet collection. All SVGs stay in `static/` as illustrations (spec 6.5); `build_sprites` unchanged.
- Added `GET /garden/bouquets` (spec 5.7; it never existed): ended months with the fixed stage, flower,
  sprite and percent, oldest first.
- Landing «Без наказаний» text is now the v5.0 one; scene label / demo note no longer mention decor.
- DB: code stopped using the tables first; `pg_dump -Fc bloom_dev` → `backups/bloom_dev_before_v5_2026-12-25.dump`
  (git- and docker-ignored), verified by restoring into a throwaway DB (row counts of all 44 tables
  identical); then migration `346b497fe99c drop game layer` (runs the downgrades of the two game
  migrations + drops their enum types; its downgrade re-creates the empty tables). Applied to bloom_dev.

### B. Stage 9: universities, what to bring, schedule display, long-term / measurable goals
- `Application` + `DocumentItem` (`/applications/`, `/applications/{id}/documents/`, `…/documents/copy`).
  Decisions: date-only deadline keeps `deadline_time` null and `deadline_at` null (no invented time);
  exact deadline → `deadline_at` in UTC, the page shows the university's time and the browser's local time.
  Time zone defaults to the site's TIME_ZONE, validated as IANA. Order: not submitted first, then by the
  exact deadline (date-only = end of that day in the university's zone, only for ordering).
  Submission = `PATCH {"submitted": true|false}` («Заявка подана» / undo; a repeat keeps the first time).
  Copy appends only titles and order (marks start empty); a foreign source or target → 404.
  Reordering: `PATCH position` renumbers the list.
- `SubjectItem` + `BagItem` (`/subjects/{id}/items/`, `GET/PATCH /bag/{date}`). The list is computed from
  the schedule on every request (so schedule changes apply at once); titles merge after collapsing spaces
  and casefolding; marks and one-off items are rows of that date only. PATCH takes one change:
  `{title, packed}` or `{title, extra: add|remove}`. Sunday has no classes.
  UI: «Что взять» button in the schedule panel → `/schedule/bag/`; things of a subject in a dialog
  from the subject row on `/study/`.
- Schedule slots show one line «09:30–10:45 · Python · 204» (§3.4).
- Goals: `long_term`, `initial/current/target/unit` (+ check constraint initial ≠ target; old goals get
  long_term = false). Measurable progress = 100 × (current − initial) / (target − initial), clamped
  0–100; `current` defaults to `initial`; equal start/target or only one of them → 400.
  Decision (v5.0 text): ordinary goal progress = share of complete milestones (status done, or all
  linked tasks done) — replaces the v4.3 average of milestone percents. Tab «Долгосрочные» on `/goals/`,
  «Добавить этап» when a goal has no milestones, long-term checkbox and current value on the goal page.
- Entry point: chip «Университеты» in the `/study/` header. Bottom bar still 5 icons (test).
- Migration `776b4507f56c`. Demo: two applications of one university, «Ноутбук» on SQL and Python
  (both Monday), a manual long-term goal (A1…C1) and a measurable one (9 of 24 books).

### C. Stage 10: terms, languages, shared practice
- Models `app/models/learning.py`: Track, Topic, Term, Language, Word, Example, Practice (as in §4); migration
  `364b18dfb04d`. Practice has a CHECK for exactly one of topic/language and one extra column `is_retry_round`
  (to show «Круг «Ещё раз»»; the retry round replaces ordered_ids with retry_ids).
- API `/tracks/`, `/topics/` (PATCH track_id moves a topic), `/terms/` (track_id, topic_id, q over title and all
  text fields), `/languages/`, `/words/` (language_id, q over expression/translation), `/words/{id}/examples/`,
  `/practice/` (start or continue; `restart` for «Начать заново»), `/practice/{id}`, `/practice/{id}/answer`.
  Ownership through the parent chain: foreign path id → 404, foreign parent id in the body → 400.
- Practice: the server shuffles card ids once; deleted cards are skipped (and not counted in «N из M»); an
  answer for another card id changes nothing; one unfinished session per topic, or per language + direction.
- Pages `/terms/`, `/languages/` (chips in /study/, links in profile), shared `static/js/practice.js`.
  `confirmButton` got an optional confirmation text: deleting a non-empty track/topic/dictionary says
  «Удалить вместе с: N карточек?». Empty topic or dictionary: «Повторить» opens the first card form.
  Code is a `<pre>` inside `.scroll-x` (no new CSS rules).
- Seed: Backend → Python (3 terms), Django (4 terms); dictionaries Корейский (배 with two meanings) and
  Французский. Tests: tests/test_learning.py (§7 tests 21, 22), seed and page tests.

### D. Stage 11: Writing with prompts, Future Me
- Models `app/models/writing.py`: Prompt, PromptSeen, WritingEntry, Letter; migration `830d77713433`.
- Prompts: 75 shared ones (5 per genre × 5 genres × en/fr/ko, the 9 spec examples included) in
  `scripts/demo.json["prompts"]`, loaded idempotently by `load_reference`. Genre codes: choice, alt_life,
  letter, mystery, debate. A dictionary is matched to prompts by its code (en-US → en), or by its name
  when it has no code, so any other language works with own prompts. SQLAdmin: «Вопросы Writing».
- Draw without repeats: prompts shown fewer times come first; after the set is used up it starts over,
  avoiding the prompt shown last (history kept in prompt_seen, nothing deleted). Shared prompts → 403 on
  PATCH/DELETE; someone else's own prompt → 404.
- Writing entries: PATCH needs `revision` (row lock); a stale one → 409 with a fixed message, the page
  keeps the text and offers «Скопировать мой текст» / «Загрузить сохранённую версию». Page: autosave 1 s
  after typing, «Сохранено» only after the answer, «Повторить» + beforeunload on failure, no save during
  IME composition, «Другой вопрос» saves a started text with the old prompt and offers a new draft.
- Future Me (§5.9, strict): list = envelopes only; GET returns `body` only for a draft or an opened letter
  (otherwise null); PATCH/DELETE of a sealed letter → 403; seal → unlock_at = midnight of open_date in the
  letter's IANA zone, fixed in UTC under a row lock; open → 403 before unlock_at, first opened_at kept;
  someone else's → 404. Every /letters response has `Cache-Control: no-store`; 422 errors on /letters drop
  the echoed input; the page HTML carries no letter data; pagehide/pageshow clear and re-check. Letters
  are not in the admin, search or any export. Open date must be after today in the chosen zone.
- Entry points: «Writing» chip in /study/, «Future Me · Письма себе» link in /diary/, profile links.
- Seed: two Writing texts (ko draft, fr finished), letter «Первое лето после школы» (17.06.2027,
  Asia/Dushanbe) and «Перед первым экзаменом» whose date passed 3 days ago (for the defence demo).
- Tests: tests/test_writing.py (§7 test 23), tests/test_letters.py (§7 test 24, server time frozen at
  23:59:59 / 00:00 Asia/Dushanbe). Network error, IME and two-tab conflict were also checked in a
  headless browser.

### E. Stage 12: checks
- §7 tests 1–27 all have tests; test_access got a v5.0 block (lists, 404 by id, nested actions, 401 for the
  new routes). Full run: 518 passed; ruff, format and scripts.check_migrations clean.
- Screenshots of all pages at 360 and 1280 px (no JS errors) compared with the pre-v5.0 set. Differences:
  removed game blocks (sidebar Valley link, achievements in profile/review, garden worlds/decor, landing
  game sections), new entry points (Study chips, «Что взять», diary → Future Me, profile links), new demo
  data (two goals) and seeded timestamps. One spec-required change: ordinary goal progress is now the share
  of completed milestones (v5.0 §3.19), so «Закрыть сессию без долгов» shows 33 % instead of 50 %.
- README pages table and screenshots (Valley → Terms), DEPLOY seed note updated.
- bloom_dev: migrated to head `830d77713433`, not reseeded, so its shared Writing prompts are empty until
  `load_reference` runs (`python -m scripts.seed_demo` would also re-create the demo user; not run).

### Fix: desktop sidebar cut off (user report)
- The sidebar was already sticky at 100vh but had no overflow handling, so links below the fold could not
  be reached. Now only the link list scrolls (thin scrollbar); the logo and the user/logout block stay
  pinned. Sidebar links are 1–2 px tighter (sidebar only; the mobile «Ещё» sheet is unchanged). Everything
  fits without scrolling at 1280×720, 1366×768 and 1920×1080; at 1280×600 the list scrolls. Test:
  `test_sidebar_scrolls_inside_and_keeps_logout_on_screen`.

## Spec v5.1 (user request, 2026-12-25)
- `Mooni_TZ_v5.1.md` is the main spec: it records the decisions already made (name Mooni, fonts, original
  icons, bell + RU/EN, decluttered Today, sticky sidebar, PostgreSQL 19, VPS + Caddy). No new features.
- `Bloom_TZ_v5.0 copy.md` (an exact duplicate of v5.0) deleted at the user's request.

### v5.1 batch (user request, 2026-12-25)
- Audit against v5.1, section by section: `docs/SPEC_AUDIT_v5.1.md` (ok / fixed / open).
- Small gaps fixed: password change in the «Аккаунт» panel (`POST /api/v1/profile/password`: current
  password + new one twice, registration rules, 204; wrong current → 400); `GET /tracks/{id}`,
  `/topics/{id}`, `/prompts/{id}`; empty-state penguin 64 px; DEPLOY.md daily cron `pg_dump` + restore.
- Structure (§8), pure moves: `models/letters.py`, `routers/api/letters.py`, `services/practice.py`,
  `services/prompts.py`. Same tables (check_migrations: no changes) and URLs. `learning._bad` /
  `_own_language` became public `bad_request` / `own_language` because practice uses them.
- Demo data (§10): the French dictionary became English (`en`, 3 words, examples); the English text is
  the one saved draft and comes from a shared prompt; the Korean text is done; the ready letter's text
  is gender-neutral. `load_reference` / `seed_demo` stay idempotent. Tested on bloom_test only.
- Browser pass (headless Edge, every page, 1280×720 and 360×800, RU and EN, throwaway `bloom_shots`):
  no console errors, no failed static/API requests, no horizontal scroll, no missing locale keys.
  Fixed: «Morning Routine» placeholder hard-coded in English; at 360 px the landing garden scene clipped
  the moon, shell and penguin (now wraps). Wide blocks on study / habits / goal pages scroll inside
  their own `.scroll-x` / `.journey` containers (by design). Screenshots: `docs/screenshots/` (13 pages).
- Defense dry run: `tests/test_defense.py`, one test per step of §10 on the demo data (flower stage
  grows, independent document lists, QuerySet «Ещё раз» round + English example, prompt → saved draft,
  class times + shared item + long-term goal, early open → 403 without the text, the ready letter opens).
- Quality (6.6, 6.8): captions now use `--text-3` (was `--muted`, 3.8:1 on cards) and are ≥ 14 px
  (`.small`, badges, help text, calendar / habit headers, bottom menu, RU/EN switch); `--muted` stays for
  placeholders and ✕. Decorative icons get `aria-hidden`; the priority badge is one `role="img"` with an
  aria-label; garden bouquets have a labelled flower. Reduced motion: CSS already switched animations
  off; smooth `scrollIntoView` now falls back to `auto` (`scrollBehavior()` in ui.js).
- Left open (look or brand change): white text on `--accent` buttons and `--accent` text at normal size
  are 3.6–3.8:1; the bell count badge is 11.5 px; empty states of the older pages keep their old icons
  (PARITY decision) instead of the penguin. See the audit file for the rest.

### Decisions on the v5.1 open items (user, 2026-12-25)
- Everything stays as it is; the accepted differences are recorded in spec §6.9. The audit file marks
  them «accepted» and the corrected spec text «done».
- DEPLOY.md: Render and Railway sections removed; VPS + Docker Compose + Caddy only.
- Demo seed: the sealed letter opens 6 months after the seed day (`open_in_months` in demo.json,
  `add_months` keeps the day or uses the last day of a shorter month); the other letter stays 3 days in
  the past. Seed and defense tests freeze the letters' clock at the seed day.

## Open questions (for the user)
- Landing headline «Сад, который растёт вместе с тобой» is kept verbatim from §6.2.1 (informal «ты», not gendered).
