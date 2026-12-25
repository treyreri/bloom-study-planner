"""HTML pages (Jinja2). Data is loaded by the page scripts from the REST API (spec 6.1)."""

from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.core.deps import DbSession, MaybePageUser, PageUser
from app.core.i18n import ref_text, translate
from app.core.templates import templates
from app.core.timeutils import local_today
from app.models.user import User
from app.services import garden as garden_service

router = APIRouter(include_in_schema=False, default_response_class=HTMLResponse)


def safe_next(value: str | None) -> str:
    """Only local paths are allowed after login (no open redirect)."""
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return "/today/"


def render(request: Request, template: str, user: User | None = None, **context) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        template,
        {"user": user, "profile": user.profile if user else None,
         "today": local_today().isoformat(), **context},
    )  # fmt: skip


def not_found(request: Request) -> HTMLResponse:
    """404 page; no route matched, so the session is taken by hand (respecting test overrides)."""
    from app.core.database import get_db
    from app.core.deps import optional_page_user

    db_factory = request.app.dependency_overrides.get(get_db, get_db)
    sessions = db_factory()
    db = next(sessions)
    try:
        user = optional_page_user(request, db)
        response = render(request, "pages/404.html", user)  # rendered now, while db is open
    finally:
        sessions.close()
    response.status_code = 404
    return response


def login_redirect(next_url: str) -> RedirectResponse:
    return RedirectResponse(f"/login/?next={quote(next_url)}", status_code=303)


# --- public -------------------------------------------------------------------------


# landing table of flowers (spec 6.4); roles are locale keys landing.roles.<code>
FLOWER_CODES = (
    "sakura", "blossom", "lily-pink", "orchid", "hydrangea", "cosmos", "eustoma", "gerbera",
)  # fmt: skip
SEASON_FLOWERS = {"winter": "orchid", "spring": "sakura", "summer": "lily-pink", "autumn": "cosmos"}


def _season(month: int) -> str:
    return ("winter", "spring", "summer", "autumn")[(month % 12) // 3]


@router.get("/")
def landing(request: Request, user: MaybePageUser, db: DbSession):
    titles = {f.code: f.title for f in garden_service.list_flowers(db)}
    season = _season(local_today().month)
    flower = SEASON_FLOWERS[season]
    return render(
        request,
        "pages/landing.html",
        user,
        flower_rows=[(code, titles.get(code, code)) for code in FLOWER_CODES],
        season_label=translate(f"seasons.{season}").lower(),
        season_flower=flower,
        season_flower_title=ref_text(titles.get(flower, flower)).lower(),
    )


@router.get("/login/")
def login_page(request: Request, user: MaybePageUser, next: str | None = None):
    if user is not None:
        return RedirectResponse(safe_next(next), status_code=303)
    return render(request, "pages/login.html", next_url=safe_next(next))


@router.get("/register/")
def register_page(request: Request, user: MaybePageUser):
    if user is not None:
        return RedirectResponse("/today/", status_code=303)
    return render(request, "pages/register.html")


# --- after login --------------------------------------------------------------------


@router.get("/today/")
def today_page(request: Request, user: PageUser):
    return render(request, "pages/today.html", user, active="today")


@router.get("/tasks/")
def tasks_page(request: Request, user: PageUser):
    return render(request, "pages/tasks.html", user, active="tasks")


# (path, template, active nav key); every page loads its data from the API
APP_PAGES = [
    ("/month/", "pages/month.html", "month"),
    ("/garden/", "pages/garden.html", "garden"),
    ("/study/", "pages/study.html", "study"),
    ("/habits/", "pages/habits.html", "habits"),
    ("/focus/", "pages/focus.html", "focus"),
    ("/diary/", "pages/diary.html", "diary"),
    ("/profile/", "pages/profile.html", "profile"),
    ("/braindump/", "pages/braindump.html", "braindump"),
    ("/wishlist/", "pages/wishlist.html", "wishlist"),
    ("/goals/", "pages/goals.html", "goals"),
    ("/routines/", "pages/routines.html", "routines"),
    ("/review/", "pages/review.html", "diary"),
    ("/reset/", "pages/reset.html", "today"),
    ("/universities/", "pages/universities.html", "universities"),
    ("/schedule/bag/", "pages/bag.html", "bag"),
    ("/terms/", "pages/terms.html", "terms"),
    ("/languages/", "pages/languages.html", "languages"),
    ("/writing/", "pages/writing.html", "writing"),
    ("/letters/", "pages/letters.html", "letters"),
]


def _page(template: str, active: str):
    def page(request: Request, user: PageUser):
        return render(request, template, user, active=active)

    return page


for _path, _template, _active in APP_PAGES:
    router.add_api_route(_path, _page(_template, _active), methods=["GET"], name=f"page_{_active}")


@router.get("/diary/entry/{entry_id}/")
def entry_page(entry_id: int, request: Request, user: PageUser, db: DbSession):
    from app.models.journal import JournalEntry

    entry = db.get(JournalEntry, entry_id)
    if entry is None or entry.user_id != user.id:
        return not_found(request)
    return render(request, "pages/entry.html", user, active="diary", entry=entry)


@router.get("/goals/{goal_id}/")
def goal_page(goal_id: int, request: Request, user: PageUser, db: DbSession):
    from app.models.goals import Goal

    goal = db.get(Goal, goal_id)
    if goal is None or goal.user_id != user.id:
        return not_found(request)
    return render(request, "pages/goal.html", user, active="goals", goal=goal)
