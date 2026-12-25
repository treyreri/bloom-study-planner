"""HTML pages (spec 6.1/6.2): login redirect, cookie access, layout and texts (6.8)."""

from datetime import date

import pytest

from tests.conftest import PASSWORD

APP_PAGES = [
    "/today/",
    "/tasks/",
    "/month/",
    "/garden/",
    "/study/",
    "/habits/",
    "/focus/",
    "/diary/",
    "/profile/",
    "/braindump/",
    "/wishlist/",
    "/goals/",
    "/routines/",
]
OTHER_PAGES = [
    "/review/",
    "/reset/",
    "/universities/",
    "/schedule/bag/",
    "/terms/",
    "/languages/",
    "/writing/",
    "/letters/",
]
# pages of the game layer removed in v5.0 (worlds, decor, achievements, Starlight Valley)
REMOVED_PAGES = ["/garden/inventory/", "/achievements/", "/valley/", "/valley/1/"]


@pytest.fixture
def logged_in(client, user_a):
    response = client.post("/api/v1/auth/login", data={"username": "alice", "password": PASSWORD})
    assert response.status_code == 200
    return client


@pytest.mark.parametrize("path", APP_PAGES)
def test_page_redirects_to_login_without_cookie(client, path):
    response = client.get(path, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == f"/login/?next={path}"


@pytest.mark.parametrize("path", APP_PAGES)
def test_page_opens_with_cookie(logged_in, path):
    response = logged_in.get(path)
    assert response.status_code == 200
    html = response.text
    assert "alice" in html  # sidebar shows the user
    # original section icons in the navigation (Decision: kept instead of *-vivid icons)
    nav = ("house", "calendar", "tasks", "books", "can", "tomato", "journal", "garden", "bow")
    for name in nav:
        assert f"/static/img/pixel-icons/{name}.svg" in html
    assert "/static/img/pixel-icons/bloom.svg" in html  # "Ещё"
    assert "/static/img/pixel-icons/back.svg" in html  # logout


def test_timer_keeps_old_pomodoro_wording(logged_in):
    # Parity with the old React UI (user decision): old wording wins over spec 6.8.
    html = logged_in.get("/today/").text
    assert "Начать помодоро" in html
    assert "Помодоро" in logged_in.get("/focus/").text


def test_bad_token_cookie_redirects(client):
    client.cookies.set("access_token", "garbage")
    response = client.get("/today/", follow_redirects=False)
    assert response.status_code == 303


@pytest.mark.parametrize("path", ["/", "/login/", "/register/"])
def test_public_pages_open(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert 'lang="ru"' in response.text


def test_login_page_redirects_when_logged_in(logged_in):
    response = logged_in.get("/login/?next=/tasks/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/tasks/"


@pytest.mark.parametrize("bad", ["//evil.example", "https://evil.example/", "/\\evil"])
def test_login_next_is_never_external(client, bad):
    html = client.get("/login/", params={"next": bad}).text
    assert 'data-next="/today/"' in html


def test_accent_and_today_on_body(logged_in):
    html = logged_in.get("/today/").text
    assert 'data-accent="pink"' in html
    assert 'data-today="' in html


def test_old_fonts_are_linked(client):
    # Parity with the old React UI: Patrick Hand + Neucha + Quicksand everywhere.
    html = client.get("/login/").text
    for family in ("Patrick+Hand", "Neucha", "Quicksand"):
        assert family in html
    assert "Comfortaa" not in html and ".otf" not in html


@pytest.mark.parametrize("path", APP_PAGES)
def test_active_page_is_marked_in_nav(logged_in, path):
    html = logged_in.get(path).text
    assert f'href="{path}" aria-current="page"' in html


def test_diary_uses_original_mood_icons(logged_in):
    html = logged_in.get("/diary/").text
    for n in range(1, 6):
        assert f"/static/img/pixel-icons/mood{n}.svg" in html
    assert "Рефлексия недели" in html and "diary-entry" in logged_in.get("/static/js/diary.js").text


def test_focus_page_has_timer_and_break_gamepad(logged_in):
    html = logged_in.get("/focus/").text
    assert "Помодоро" in html and "Старт" in html and "Сброс" in html
    assert "/static/img/pixel/gamepad.svg" in html
    assert "chart.js" in html.lower()


def test_profile_page_shows_account(logged_in):
    html = logged_in.get("/profile/").text
    assert "alice@example.com" in html
    assert 'value="pink" checked' in html
    assert 'id="account-title"' in html and "Аккаунт" in html and "С нами с" in html
    assert 'id="password-form"' in html and 'autocomplete="current-password"' in html


def test_profile_accent_changes_body(logged_in):
    csrf = logged_in.cookies.get("csrf_token")
    response = logged_in.patch(
        "/api/v1/profile", data={"accent_color": "lavender"}, headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 200
    assert 'data-accent="lavender"' in logged_in.get("/today/").text


def test_no_gendered_or_informal_texts(logged_in):
    """Spec 6.8: neutral wording; spot-check typical forms from the old UI."""
    banned = ["Добавь", "Начни", "сделала", "молодец", "Ты ", " ты "]
    for path in APP_PAGES + OTHER_PAGES:
        html = logged_in.get(path).text
        for word in banned:
            assert word not in html, (path, word)


@pytest.mark.parametrize("path", ["/", "/login/", "/register/"])
def test_product_is_called_mooni(client, path):
    """Decision: product renamed to Mooni (branding only; technical names stay bloom)."""
    html = client.get(path).text
    assert "· Mooni</title>" in html
    assert ">Bloom<" not in html and " Bloom</a>" not in html
    assert "/static/css/bloom.css" in html  # technical file names unchanged


def test_openapi_title_is_mooni(client):
    assert client.get("/openapi.json").json()["info"]["title"] == "Mooni API"


def test_js_is_revalidated(client):
    response = client.get("/static/js/ui.js")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"


def test_unknown_page_shows_penguin_404(client):
    response = client.get("/no-such-page/")
    assert response.status_code == 404
    assert "/static/img/pixel/penguin.svg" in response.text
    assert "Такой страницы нет" in response.text


def test_unknown_page_404_for_logged_in_links_to_today(logged_in):
    response = logged_in.get("/no-such-page/")
    assert response.status_code == 404
    assert 'href="/today/"' in response.text


def test_api_404_stays_json(client, headers_a):
    response = client.get("/api/v1/tasks/999999", headers=headers_a)
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")


def test_landing_sections(client, reference):
    html = client.get("/").text
    # old landing first: hero (4 stage icons, «Начать цвести») + 4 sticker cards, then spec sections
    assert "Начать цвести" in html and 'class="features"' in html
    for name in ("seedling", "stem", "bud", "bouquet"):
        assert f"/static/img/pixel-icons/{name}.svg" in html
    assert html.index('class="features"') < html.index("Всё для учёбы — в одном саду")
    assert "Всё для учёбы — в одном саду" in html
    for name in ("calendar", "books", "can", "tomato", "journal"):  # original icons on module cards
        assert f"/static/img/pixel-icons/{name}.svg" in html
    assert "/static/img/pixel/goals.svg" in html
    for code in (
        "sakura",
        "blossom",
        "lily-pink",
        "orchid",
        "hydrangea",
        "cosmos",
        "eustoma",
        "gerbera",
    ):
        assert f"/static/img/flowers/{code}/bloom.svg" in html
    assert "Космея" in html  # titles from the Flower table
    assert "Дипломный проект · FastAPI · 2026" in html
    assert "lotus" not in html


def test_journal_entry_page(logged_in, db, user_a, user_b):
    from app.models.journal import JournalEntry

    mine = JournalEntry(user_id=user_a.id, title="Мой день", text="", date=date(2026, 5, 1))
    other = JournalEntry(user_id=user_b.id, title="Чужой день", text="", date=date(2026, 5, 1))
    db.add_all([mine, other])
    db.commit()
    page = logged_in.get(f"/diary/entry/{mine.id}/")
    assert page.status_code == 200
    assert "Мой день" in page.text
    assert 'href="/diary/" aria-current="page"' in page.text
    response = logged_in.get(f"/diary/entry/{other.id}/")
    assert response.status_code == 404
    assert "Чужой день" not in response.text
    assert logged_in.get("/diary/entry/999999/").status_code == 404


def test_today_is_decluttered(logged_in):
    """«В этот день» and timer minutes live on /diary/ and /focus/ only; no activity streak."""
    html = logged_in.get("/today/").text
    for gone in ('id="otd-block"', 'id="streak-days"', 'id="focus-today"', 'id="focus-week"'):
        assert gone not in html
    assert "Начать помодоро" in html and 'href="/focus/?start=1"' in html


@pytest.mark.parametrize("path", OTHER_PAGES)
def test_review_and_reset_pages(logged_in, client, path):
    assert logged_in.get(path).status_code == 200


def test_review_and_reset_need_login(client):
    for path in OTHER_PAGES:
        assert client.get(path, follow_redirects=False).status_code == 303


def test_reset_page_has_penguin_and_neutral_greeting(logged_in):
    html = logged_in.get("/reset/").text
    assert "С возвращением! Начнём потихоньку 🌷" in html
    assert "/static/img/pixel/penguin.svg" in html
    assert "Пропустить мастер" in html


def test_focus_page_has_concentration_tab(logged_in):
    html = logged_in.get("/focus/").text
    assert "Помодоро" in html and "Режим концентрации" in html


def test_routines_use_moon_star(logged_in):
    assert "/static/img/pixel/moon-star.svg" in logged_in.get("/routines/").text


def test_goal_page(logged_in, db, user_a, user_b):
    from app.models.goals import Goal

    mine = Goal(user_id=user_a.id, title="Моя цель", start_date=date(2026, 5, 1))
    other = Goal(user_id=user_b.id, title="Чужая цель", start_date=date(2026, 5, 1))
    db.add_all([mine, other])
    db.commit()
    page = logged_in.get(f"/goals/{mine.id}/")
    assert page.status_code == 200 and "Моя цель" in page.text
    response = logged_in.get(f"/goals/{other.id}/")
    assert response.status_code == 404 and "Чужая цель" not in response.text


def test_landing_garden_section_5(client, reference):
    """§6.2.1 section 5: season, demo scene with the penguin, bouquet collection; no game blocks."""
    html = client.get("/").text
    for code in ("moon-star", "pearl-shell", "penguin"):
        assert f"/static/img/pixel/{code}.svg" in html
    assert "Коллекция букетов" in html and "демонстрационные" in html
    for gone in (
        "data-world=",
        "Garden Progress",
        "landing-valley",
        "Starlight Valley",
        "достижен",
        "декорац",
        "landing.js",
    ):
        assert gone not in html, gone
    assert "Цветок не вянет. Букеты сохраняются." in html


def test_garden_page_is_bouquets_only(logged_in):
    html = logged_in.get("/garden/").text
    assert 'id="garden"' in html and 'id="garden-summary"' in html
    for gone in (
        "Миры",
        "Memory Corner",
        "Garden Progress",
        "/garden/inventory/",
        "/achievements/",
        "/valley/",
        "garden-worlds.js",
    ):
        assert gone not in html, gone


def test_profile_has_no_achievements(logged_in):
    html = logged_in.get("/profile/").text
    assert 'id="profile-achievements"' not in html and "/achievements/" not in html


@pytest.mark.parametrize("path", REMOVED_PAGES)
def test_removed_pages_are_404(logged_in, path):
    assert logged_in.get(path).status_code == 404


def test_no_links_to_removed_routes(logged_in, client, reference):
    """§7 test 27: no page links to a removed route (sidebar, «Ещё» sheet, landing, profile)."""
    pages = [client.get("/").text] + [logged_in.get(p).text for p in [*APP_PAGES, *OTHER_PAGES]]
    for html in pages:
        for gone in REMOVED_PAGES[:3]:
            assert f'href="{gone}' not in html, gone


def test_goal_page_offers_add_milestone_and_long_term(logged_in, db, user_a):
    from app.models.goals import Goal

    goal = Goal(user_id=user_a.id, title="Арабский", start_date=date(2026, 12, 1))
    db.add(goal)
    db.commit()
    html = logged_in.get(f"/goals/{goal.id}/").text
    assert 'id="add-first-ms"' in html and "Добавить этап" in html
    assert 'id="goal-long"' in html and 'id="goal-values"' in html


def test_goals_page_has_long_term_tab(logged_in):
    html = logged_in.get("/goals/").text
    assert 'data-status="long"' in html and "Долгосрочные" in html
    assert 'name="initial"' in html and 'name="target"' in html


def test_study_links_new_sections(logged_in):
    """New sections are reached from inside «Учёба» (spec 6.2), not from the bottom bar."""
    html = logged_in.get("/study/").text
    assert 'href="/universities/"' in html and 'href="/schedule/bag/"' in html
    assert 'id="items-dialog"' in html
    assert 'href="/terms/"' in html and 'href="/languages/"' in html


def test_profile_links_new_sections(logged_in):
    html = logged_in.get("/profile/").text
    for path in ("/universities/", "/terms/", "/languages/", "/writing/", "/letters/"):
        assert f'href="{path}"' in html


def test_terms_and_languages_pages_use_shared_practice(logged_in):
    terms = logged_in.get("/terms/").text
    assert 'id="practice"' in terms and 'id="term-dialog"' in terms and 'name="code"' in terms
    langs = logged_in.get("/languages/").text
    assert 'id="practice"' in langs and 'id="word-dialog"' in langs and 'value="rtl"' in langs


def test_bottom_bar_keeps_five_icons(logged_in):
    import re

    html = logged_in.get("/today/").text
    bar = html.split('class="bottom-nav"', 1)[1].split("</nav>", 1)[0]
    assert len(re.findall(r"<a |<button ", bar)) == 5


def test_writing_and_future_me_entry_points(logged_in):
    assert 'href="/writing/"' in logged_in.get("/study/").text
    assert 'href="/letters/"' in logged_in.get("/diary/").text
    writing = logged_in.get("/writing/").text
    for marker in ('id="w-body"', 'data-genre="mystery"', 'id="w-retry"', 'id="w-conflict"'):
        assert marker in writing
    letters = logged_in.get("/letters/").text
    assert 'id="seal-dialog"' in letters and 'list="letter-tz-list"' in letters


def test_sidebar_scrolls_inside_and_keeps_logout_on_screen(logged_in):
    """Desktop sidebar: sticky full height; only the link list scrolls (logo and logout stay)."""
    import re
    from pathlib import Path

    css = Path("app/static/css/bloom.css").read_text(encoding="utf-8")
    desktop = css.split("@media (min-width: 900px) {", 1)[1].split("\n}\n", 1)[0]
    sidebar = re.search(r"\.sidebar \{([^}]*)\}", desktop).group(1)
    assert "position: sticky" in sidebar and "top: 0" in sidebar and "height: 100vh" in sidebar
    nav = re.search(r"\.sidebar > nav \{([^}]*)\}", desktop).group(1)
    assert "overflow-y: auto" in nav and "min-height: 0" in nav and "scrollbar-width: thin" in nav
    assert ".sidebar .brand, .sidebar-user { flex-shrink: 0; }" in desktop
    html = logged_in.get("/today/").text
    aside = html.split('<aside class="sidebar"', 1)[1].split("</aside>", 1)[0]
    nav_html = aside.split("<nav>", 1)[1].split("</nav>", 1)[0]
    # logout sits outside the scrolling list, so it is always on screen
    assert "data-logout" in aside and "data-logout" not in nav_html
