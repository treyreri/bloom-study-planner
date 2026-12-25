# Parity with the old React UI

Reference: the old React/Vite frontend (`frontend/src`) running against the old Django API (both removed after this audit; they remain in git history).
Method: every page was screenshotted in the old app and the new app at 1280 px and 390 px
(demo user, same day) and compared side by side. Rule from the user: the spec only adds features;
it must not remove or restyle anything the old UI had.

✓ = present and matching. ✓* = present, differs on purpose (user decision or spec, see notes).

## Layout and design system

| Old feature / visual detail | Present | Fix / note |
|---|---|---|
| `bloom.css` + `bloom-extra.css` palette, cards, pixel hearts above cards, shadows | ✓ | ported as-is into `app/static/css/bloom.css` |
| Fonts Patrick Hand / Neucha (Cyrillic) / Quicksand | ✓ | user decision: old fonts instead of the spec fonts |
| Sidebar (desktop) and bottom nav with «Ещё» (mobile), old pixel icons | ✓ | new spec pages added under a divider (Brain Dump, Wishlist, Goals, Routines, Starlight Valley) |
| Logo: pink pixel heart + name | ✓* | name «Mooni» instead of «Bloom» (user decision); heart favicon kept |
| Pixel cursor, pixel icons, per-month flower sprites | ✓ | |
| Animations `grow`, `pulse`, `fall` (confetti hearts), `pixel-hop`, `pixel-sway`, `toast-in`, `bell-ring` | ✓ | same keyframes; off under `prefers-reduced-motion` |
| Toasts, confetti + «Всё сделано!» toast when the day's tasks are done | ✓ | `static/js/ui.js` |
| Deadline toast on page load | ✓ | |
| Empty states (old texts and icons) | ✓ | penguin is used only in new spec features |
| Accent colour switch (pink / lavender / peach) | ✓ | |

## RU/EN switch and bell

| Old feature | Present | Fix / note |
|---|---|---|
| RU/EN switch (top right on every page, also landing / login / register / 404) | ✓ | a `lang` cookie (default ru) instead of localStorage; `t()` in Jinja and JS; old locale keys reused; English added for every newer text |
| Reference data in English (flowers, decor, worlds, achievements, valley) | ✓ | `refText` / `refPatterns` in en.json, `RefStr` on response schemas |
| Server errors in English | ✓ | `serverErrors` / `serverErrorPatterns` |
| Notification bell on /today/ with counter «9+», dropdown, ring animation | ✓ | only on /today/, as before; refreshes after task / deadline changes (`bloom:data-changed`) |

## Pages

| Old page / detail | Present | Fix / note |
|---|---|---|
| **Today**: «Привет, …!» + tulip, date, «Начать помодоро» button | ✓ | |
| Today: quote of the day | ✓ | |
| Today: tasks card (quick add, heart checkbox, priority / subject chips, move to tomorrow, delete) | ✓* | filled heart = bright `--accent` #FF0080 (user decision); pulse and 0.5 opacity of done tasks kept |
| Today: nearest deadline | ✓* | one line «Title · через N дней» (user declutter) |
| Today: habits, flower of the month with progress bar | ✓ | |
| Today: Focus stats card | ✓* | removed on purpose (user declutter); minutes are on /focus/ |
| **My Month**: calendar with heart markers, today framed, legend with hearts | ✓ | spec adds «Цветок месяца: …» and the flower select |
| Month: plan card (title, goal, focus goals, edit pencil), tasks of the selected day | ✓ | |
| **To-do List**: filters, search, priority icons (bloom / tulip / rose), pagination, task dialog | ✓ | the old page showed duplicate tasks (old bug), not copied |
| **Study**: single page, anchor chips, subjects with teacher / room, edit buttons | ✓ | old single page restored (no tabs) |
| Study: deadlines with countdown lines «До … осталось N дней» + edit, weekly schedule grid | ✓ | |
| **Habits**: month grid with heart cells, streaks, add / delete | ✓* | subtitle removed (user decision); routines link added |
| **Focus**: «Помодоро» tab, timer «Старт / Сброс / Пропустить», subject select, stats, donut chart | ✓ | spec adds the «Режим концентрации» tab |
| Focus: delete a session | ✓ | restored, `DELETE /api/v1/pomodoro/{id}` (owner-only, tested) |
| **Diary**: «Diary» + mail icon, subtitle «Раз в неделю — честный разговор с собой.» | ✓ | |
| Diary: reflection form (week picker + range, mood faces, three questions) | ✓ | spec adds «План на следующую неделю» |
| Diary: past weeks on pink notebook paper (left pink border, ruled lines) with mood, edit / delete | ✓ | journal entries use the same `diary-entry` paper |
| Diary: tabs | ✓* | added for spec features (entries, archive, on this day); reflections stay the default tab |
| **Garden**: «Мой сад» + summary counters, month cards (sprite, %, saved / still growing badge), legend | ✓ | spec adds season line, inventory / achievements / valley buttons, worlds tabs; subtitle removed (user) |
| **Profile**: large avatar, username / email, avatar upload, greeting name, accent, semester goal, Save | ✓* | avatar limit 5 MB (spec; old said 2 MB); spec adds achievements; the «Аккаунт» panel (username, email, member since) from the stage-5 FastAPI page is kept |
| Profile: developer (Swagger) block | ✓ | admin only |
| **Landing**: header with switch + login, hero (4 stage icons, name, lead, «Начать цвести», «Уже есть аккаунт? Войти»), 4 feature cards | ✓ | spec 6.2.1 sections follow below in the old style |
| **Login**: «С возвращением» + tulip, autofocus on the first field | ✓* | label «Имя пользователя или email» (login by email is a spec feature); subtitle removed (user) |
| **Register**: «Начать цвести» + seedling, help texts, password rules, autofocus | ✓* | email required (spec §4); only the two password rules the server enforces are listed |
| 404 page | ✓ | |

## Wording

| Old detail | Present | Note |
|---|---|---|
| Page titles «My Month», «To-do List», «Study», «Habits», «Focus», «Diary» | ✓ | user decision |
| «Помодоро», «Начать помодоро», «Старт / Сброс / Пропустить» | ✓ | user decision (instead of the spec «Учебный таймер») |

## Removed on purpose (user decision; do not restore)

- Subtitles: /month/ «По умолчанию — цветок сезона.», /habits/ «Нажми на сердечко…», /focus/ texts,
  Memory Garden subtitle, /diary/entry/ «Тот же тег…», /garden/ intro + «Каждый месяц — новый цветок…»
  + Memory Corner text, inventory / achievements / braindump / wishlist / goals / routines subtitles,
  /valley/ «Небесная долина открывается…», /login/ «Вход в планер Mooni», /register/ «Планер для учёбы…».
- /today/: streak, «В этот день», Focus stats card.

## Could not be restored or left different

- The quote of the day stays in Russian in EN mode (it is server data, not UI text).
- Pydantic's built-in validation messages (for example a malformed email) stay in English in RU mode.
- User data (task names, notes) is not translated.
- The old Tasks page showed every task twice: an old bug, not copied.
- The old donut chart on /focus/ did not render in the reference screenshot; the new one renders.
