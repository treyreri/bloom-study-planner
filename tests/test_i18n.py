"""RU / EN switch (parity with the old React app): cookie, both dictionaries, translated
reference data and server messages."""

import json
import re
from pathlib import Path

import pytest

from app.core.i18n import LOCALES_DIR, current_lang, ref_text, server_message, translate
from tests.conftest import PASSWORD

ROOT = Path(__file__).resolve().parent.parent
EN_ONLY = {"serverErrors", "serverErrorPatterns", "refText", "refPatterns"}


def load(lang):
    return json.loads((LOCALES_DIR / f"{lang}.json").read_text(encoding="utf-8"))


def flat_keys(node, prefix=""):
    keys = set()
    for key, value in node.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            keys |= flat_keys(value, f"{path}.")
        else:
            keys.add(path)
    return keys


def base_key(key):
    return re.sub(r"_(one|few|many|other)$", "", key)


def test_both_dictionaries_have_the_same_keys():
    ru = {k for k in flat_keys(load("ru")) if k.split(".")[0] not in EN_ONLY}
    en = {k for k in flat_keys(load("en")) if k.split(".")[0] not in EN_ONLY}
    # Russian has _few/_many forms English does not need
    assert {base_key(k) for k in ru} == {base_key(k) for k in en}


def test_every_key_used_in_templates_and_scripts_exists():
    known = {base_key(k) for k in flat_keys(load("ru"))}
    used = set()
    # whole keys only: t('a.b') / t('a.b', …); built keys like t('landing.m' ~ n) are skipped
    pattern = re.compile(r"\bt[mr]?\(\s*['\"]([a-zA-Z][\w.-]*\w)['\"]\s*[,)]")
    templates = (ROOT / "app" / "templates").rglob("*.html")
    files = [*templates, *(ROOT / "app" / "static" / "js").glob("*.js")]
    for path in files:
        used |= set(pattern.findall(path.read_text(encoding="utf-8")))
    missing = {
        key for key in used if key not in known and not any(k.startswith(f"{key}.") for k in known)
    }
    assert not missing


def test_no_bloom_branding_left_in_dictionaries():
    for lang in ("ru", "en"):
        assert "Bloom" not in (LOCALES_DIR / f"{lang}.json").read_text(encoding="utf-8")


def test_plural_forms():
    assert translate("tasks.count", lang="ru", count=1) == "1 задача"
    assert translate("tasks.count", lang="ru", count=3) == "3 задачи"
    assert translate("tasks.count", lang="ru", count=11) == "11 задач"
    assert translate("tasks.count", lang="en", count=1) == "1 task"
    assert translate("tasks.count", lang="en", count=5) == "5 tasks"


@pytest.fixture
def logged_in(client, user_a):
    response = client.post("/api/v1/auth/login", data={"username": "alice", "password": PASSWORD})
    assert response.status_code == 200
    return client


def test_default_language_is_russian(logged_in):
    html = logged_in.get("/today/").text
    assert '<html lang="ru">' in html and "Начать помодоро" in html
    assert 'data-lang="ru" aria-pressed="true"' in html


def test_cookie_switches_pages_to_english(logged_in):
    logged_in.cookies.set("lang", "en")
    html = logged_in.get("/today/").text
    assert '<html lang="en">' in html
    assert "Start a pomodoro" in html and "Начать помодоро" not in html
    assert 'data-lang="en" aria-pressed="true"' in html
    assert "To-do List" in logged_in.get("/tasks/").text


def test_unknown_language_falls_back_to_russian(logged_in):
    logged_in.cookies.set("lang", "de")
    assert '<html lang="ru">' in logged_in.get("/today/").text


def test_switch_on_auth_pages_and_landing(client):
    for path in ("/", "/login/", "/register/"):
        assert 'class="lang-switch"' in client.get(path).text


def test_bell_only_on_today(logged_in):
    assert 'id="bell-btn"' in logged_in.get("/today/").text
    for path in ("/tasks/", "/month/", "/diary/"):
        html = logged_in.get(path).text
        assert 'id="bell-btn"' not in html and 'class="lang-switch"' in html


def test_reference_data_in_english(logged_in, reference):
    assert logged_in.get("/api/v1/flowers/").json()[0]["title"] == "Сакура"
    logged_in.cookies.set("lang", "en")
    assert logged_in.get("/api/v1/flowers/").json()[0]["title"] == "Sakura"
    html = logged_in.get("/").text
    assert "Sakura alley" in html and "Garden worlds" in html


def test_every_server_error_has_an_english_text():
    en = load("en")
    known, patterns = en["serverErrors"], en["serverErrorPatterns"]
    message = re.compile(
        r'(?:detail=|ValueError\(|check_related\([^)]*?)\s*f?"([^"]*[А-Яа-яЁё][^"]*)"'
    )
    missing = []
    for path in (ROOT / "app").rglob("*.py"):
        for text in message.findall(path.read_text(encoding="utf-8")):
            if "{" in text:  # f-strings: checked with their values below
                continue
            if text not in known and not any(re.search(p, text) for p, _ in patterns):
                missing.append(text)
    assert not missing
    token = current_lang.set("en")
    try:
        assert server_message("Не найдено.") == "Not found."
        assert server_message("Не больше 3 фокус-целей.") == "No more than 3 focus goals."
        assert ref_text("Ещё 13 дней — и откроется Moonlit Observatory 🌟") == (
            "13 more days — and Moonlit Observatory opens 🌟"
        )
    finally:
        current_lang.reset(token)


def test_error_details_follow_the_language(client):
    client.cookies.set("lang", "en")
    response = client.post("/api/v1/auth/login", data={"username": "nobody", "password": "x"})
    assert response.json()["detail"] == "Wrong username or password."
