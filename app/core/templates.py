"""Jinja2 templates: shared globals for every page (navigation, language, today's date)."""

from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.core.config import BASE_DIR, settings
from app.core.i18n import LANGUAGES, current_lang, ref_text, t_markup, translate

APP_DIR = BASE_DIR / "app"
STATIC_DIR = APP_DIR / "static"
templates = Jinja2Templates(directory=APP_DIR / "templates")

# (key, url, label key, original icon, shown in the mobile bottom bar) — as in the old AppLayout
NAV_ITEMS = [
    ("today", "/today/", "nav.today", "house", True),
    ("month", "/month/", "nav.month", "calendar", True),
    ("tasks", "/tasks/", "nav.tasks", "tasks", True),
    ("study", "/study/", "nav.study", "books", False),
    ("habits", "/habits/", "nav.habits", "can", False),
    ("focus", "/focus/", "nav.focus", "tomato", True),
    ("diary", "/diary/", "nav.diary", "journal", False),
    ("garden", "/garden/", "nav.garden", "garden", False),
    ("profile", "/profile/", "nav.profile", "bow", False),
]

# sections added by the spec, all visible in the sidebar group and the «Ещё» sheet (user request):
# (key, url, label key, icon path)
EXTRA_NAV = [
    ("universities", "/universities/", "nav.universities", "/static/img/pixel/universities.svg"),
    ("terms", "/terms/", "nav.terms", "/static/img/pixel/terms.svg"),
    ("languages", "/languages/", "nav.languages", "/static/img/pixel/languages.svg"),
    ("writing", "/writing/", "nav.writing", "/static/img/pixel/writing.svg"),
    ("bag", "/schedule/bag/", "nav.bag", "/static/img/pixel/bag.svg"),
    ("letters", "/letters/", "nav.letters", "/static/img/pixel/letters.svg"),
    ("braindump", "/braindump/", "nav.braindump", "/static/img/pixel/braindump.svg"),
    ("wishlist", "/wishlist/", "nav.wishlist", "/static/img/pixel/wishlist.svg"),
    ("goals", "/goals/", "nav.goals", "/static/img/pixel/goals.svg"),
    ("routines", "/routines/", "nav.routines", "/static/img/pixel/moon-star.svg"),
]


def static_version() -> str:
    """Changes when any CSS or JS file changes, so browsers do not keep old copies."""
    files = [*STATIC_DIR.glob("css/*.css"), *STATIC_DIR.glob("js/*.js")]
    return str(int(max((f.stat().st_mtime for f in files), default=0)))


templates.env.globals.update(
    nav_items=NAV_ITEMS,
    extra_nav=EXTRA_NAV,
    static_version=static_version,
    t=translate,
    tm=t_markup,
    ref=ref_text,
    current_lang=lambda: current_lang.get(),
    languages=LANGUAGES,
    site_tz=settings.TIME_ZONE,
)


def asset_exists(relative: str) -> bool:
    return (STATIC_DIR / Path(relative)).exists()
