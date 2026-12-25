# Code vs spec v5.1 — audit

Spec: `Mooni_TZ_v5.1.md`. Audited 2026-12-25, section by section.
Status: **ok** = matches; **fixed** = small gap fixed in the code; **accepted** = the code differs from the
mock-ups and the user decided to keep it (recorded in spec §6.9); **done** = the spec text was corrected.
Updated 2026-12-25 after the user's decisions: no open items left except the two notes at the end.

| Section | Status | Note |
| --- | --- | --- |
| Что изменилось в v5.1 | ok | Mooni name, Google Fonts (Patrick Hand / Neucha / Quicksand), header RU/EN, bell on Today, sticky sidebar, decluttered Today, Python 3.13, PG19 on 5437, VPS + Compose + Caddy, CI |
| 1. Общая идея | ok | |
| 2. Роли | ok | User / admin (SQLAdmin, `is_admin`) |
| 3.1 Аккаунт | fixed | Password change was missing: added `POST /api/v1/profile/password` (current + new password, same rules as registration, 204) and a form in the «Аккаунт» panel. Name, email, member-since were already there |
| 3.2 План на месяц | ok | |
| 3.3 Задачи | accepted | Priority icons stay bloom/tulip/rose (§6.9 «Значки приоритетов и favicon»). Filters, ordering, move-to-tomorrow, 20/page: ok |
| 3.4 Учёба | ok | |
| 3.5 Привычки | ok | Pause, streak |
| 3.6 Рутины | ok | sakura / moon-star icons |
| 3.7 Учебный таймер | accepted | Section name stays «Помодоро» (§6.9) |
| 3.8 Focus Mode | ok | Gamepad on the break screen |
| 3.9 Сад и букеты | ok | |
| 3.10 Университеты | ok | Independent document lists per application |
| 3.11 Термины | fixed | Added `GET /tracks/{id}` and `GET /topics/{id}` (were list-only). Practice with «Ещё раз»: ok |
| 3.12 Языки | ok | |
| 3.13 Writing | fixed | Added `GET /prompts/{id}`. Draw without repeats, autosave, conflict 409: ok |
| 3.14 Что взять | ok | |
| 3.15 Рефлексия / обзор недели | ok | |
| 3.16 Дневник | ok | Search is a field inside the «Записи» tab (see 6.2) |
| 3.17 В этот день | ok | Lives in the diary, not on Today |
| 3.18 Future Me | ok | 403 before unlock, body never sent for a sealed letter, `no-store` |
| 3.19 Цели | ok | Progress 33% for 1 of 3 milestones is by spec |
| 3.20 Brain Dump | ok | |
| 3.21 Wishlist | ok | |
| 3.22 Gentle Reset | ok | `last_active_at` throttled hourly |
| 3.23 Сегодня | ok | |
| 4. Модели | ok | All tables and CHECKs present; `check_migrations` clean. Letter moved to `models/letters.py` (no schema change) |
| 5.1 Auth и профиль | fixed | `/profile/password` added (spec table doesn't list it, but 6.2 requires password change) |
| 5.2–5.8 | ok | Paths, 201/204, `{items,total,page,pages}` |
| 5.9 Новые разделы | fixed | GET-by-id for tracks/topics/prompts (above); ownership 404 tests extended to them |
| 5.10 Технические требования | ok | Thin routers, `get_owned_or_404`, 400 for foreign related ids, ilike search, ordering, Swagger summaries |
| 6.1 Технологии | ok | Jinja2 + vanilla ES modules, Chart.js CDN, no bundler |
| 6.2 Страницы | done / accepted | Done in the spec: the bell is on «Сегодня» with a count badge; locales are `app/static/locales/`. Accepted (user decision, not listed in §6.9): the diary has 4 tabs, search is a field inside «Записи» instead of a separate «поиск» tab |
| 6.2.1 Лендинг | fixed / accepted | Fixed: at 360 px the garden scene clipped the moon, shell and penguin (now wraps). Accepted: the first screen stays the old one (§6.9) |
| 6.3 Дизайн-система | fixed / accepted | Fixed: readable secondary text moved from `--muted` to `--text-3`. Accepted (user decision, not listed in §6.9): only `cursor-pointer.png` is applied, the arrow `cursor.png` is not |
| 6.4 Пиксельные цветы | accepted | Favicon (heart) and priority icons as made (§6.9) |
| 6.5 Новые пиксельные элементы | ok | |
| 6.6 Пиксель-арт | fixed / accepted | Fixed: empty-state penguin 72 → 64 px; decorative icons/images get `aria-hidden`; priority badge is one `role="img"` + aria-label; garden bouquet flower labelled; smooth scrolling respects reduced motion. Accepted (§6.9): module icons 56 px; older pages keep their own empty-state icons, the penguin is in the v5.0 sections |
| 6.7 Новые экраны | ok | |
| 6.8 Тексты | fixed / accepted | Fixed: captions use `--text-3` and are ≥ 14 px. Accepted (§6.9): white text on `--accent` buttons and `--accent` text at normal size (3.6–3.8:1); count badges (bell) under 14 px |
| 7. Тесты и нефункциональные | fixed / done | DEPLOY.md: daily cron `pg_dump` + restore; Render and Railway sections removed (VPS + Caddy only). Done in the spec: `create_admin` is listed once |
| 8. Структура | fixed / done | Split to match the tree: `models/letters.py`, `routers/api/letters.py`, `services/practice.py`, `services/prompts.py` (pure moves). Done in the spec: no `*-vivid.svg`, no `js/timer.js` in the tree |
| 9. План работы | fixed | DEPLOY.md describes the VPS with Docker Compose and Caddy only |
| 10. Сценарий защиты | fixed | Demo data completed (English dictionary with examples, a draft from a prompt, letters; the sealed letter opens 6 months after seeding, the other one is already openable). `tests/test_defense.py` covers the 6 steps |

Notes on the spec text (not fixed in the code, nothing to decide unless you want to):
- §8 tree still shows `locales/` directly under `app/` (line «├── locales/»); §6.2 already says `app/static/locales/`.
- §2 lists «иконки» among the admin reference data; there is no such model (SQLAdmin has users, profiles, quotes,
  seasons, flowers and Writing prompts).
