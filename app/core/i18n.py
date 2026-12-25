"""
Russian / English interface (the RU | EN switch of the old React app, now server side).

One dictionary per language in app/static/locales/<lang>.json, shared by Jinja (t() in
templates), the services (texts made by the server) and the browser (static/js/i18n.js loads
the same file). Keys and the {{name}} / _one/_few/_many/_other conventions are the ones of
the old react-i18next files.
The language comes from the `lang` cookie (default ru) and lives in a context variable per request.
"""

import json
import re
from contextvars import ContextVar
from functools import cache

from markupsafe import Markup, escape

from app.core.config import BASE_DIR

LANGUAGES = ("ru", "en")
DEFAULT_LANG = "ru"
COOKIE = "lang"
LOCALES_DIR = BASE_DIR / "app" / "static" / "locales"

current_lang: ContextVar[str] = ContextVar("current_lang", default=DEFAULT_LANG)


def normalize(value: str | None) -> str:
    return value if value in LANGUAGES else DEFAULT_LANG


@cache
def messages(lang: str) -> dict:
    return json.loads((LOCALES_DIR / f"{lang}.json").read_text(encoding="utf-8"))


def _lookup(lang: str, key: str):
    node = messages(lang)
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def plural_form(lang: str, n: int) -> str:
    if lang == "ru":
        n10, n100 = abs(n) % 10, abs(n) % 100
        if n10 == 1 and n100 != 11:
            return "one"
        if 2 <= n10 <= 4 and not 12 <= n100 <= 14:
            return "few"
        return "many"
    return "one" if n == 1 else "other"


def _interpolate(text: str, params: dict) -> str:
    return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: str(params.get(m.group(1), m.group(0))), text)


def translate(key: str, lang: str | None = None, **params):
    """t('tasks.count', count=3) → «3 задачи». Arrays (months, weekdays) come back as they are."""
    lang = normalize(lang or current_lang.get())
    for candidate in (lang, DEFAULT_LANG):
        value = None
        if "count" in params:
            form = plural_form(candidate, int(params["count"]))
            value = _lookup(candidate, f"{key}_{form}") or _lookup(candidate, f"{key}_other")
        if value is None:
            value = _lookup(candidate, key)
        if value is not None:
            return _interpolate(value, params) if isinstance(value, str) else value
    return key


t = translate


def t_markup(key: str, **parts) -> Markup:
    """Text with inline pieces, like <Trans>: «<done/> — выполнено» with done=Markup('<img …>')."""
    text = str(
        escape(translate(key, **{k: v for k, v in parts.items() if not isinstance(v, Markup)}))
    )
    for name, value in parts.items():
        if isinstance(value, Markup):
            text = text.replace(f"&lt;{name}/&gt;", str(value))
    return Markup(text)


def server_message(text: str) -> str:
    """Error details from the services are written in Russian; in English they are looked up
    in `serverErrors` (exact text) and `serverErrorPatterns` (regexes), as in the old app."""
    if current_lang.get() == DEFAULT_LANG or not isinstance(text, str):
        return text
    known = _lookup("en", "serverErrors") or {}
    if text in known:
        return known[text]
    for pattern, replacement in _lookup("en", "serverErrorPatterns") or []:
        if re.search(pattern, text):
            return re.sub(pattern, replacement.replace("$", "\\"), text)
    return text


def ref_text(text: str) -> str:
    """Reference data (flower, decor, world, achievement, territory and object texts) and the
    messages built from it are stored in Russian; in English the exact text is looked up in
    `refText`, texts with numbers or names in `refPatterns` (pattern, "$1 …" replacement; every
    captured group is itself looked up in `refText`)."""
    if current_lang.get() == DEFAULT_LANG or not isinstance(text, str) or not text:
        return text
    known = _lookup("en", "refText") or {}
    if text in known:
        return known[text]
    for pattern, replacement in _lookup("en", "refPatterns") or []:
        match = re.fullmatch(pattern, text)
        if match:
            groups = [known.get(g, g) for g in match.groups()]
            return re.sub(r"\$(\d)", lambda m, gs=groups: gs[int(m.group(1)) - 1], replacement)
    return text
