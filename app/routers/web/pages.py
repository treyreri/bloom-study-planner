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
        worlds=_landing_worlds(db),
        valley_demo_streak=VALLEY_DEMO_STREAK,
        valley_territories=_landing_valley(db),
    )


def _landing_worlds(db) -> list[dict]:
    """World tabs of landing section 5 from the reference table (open = no unlock rule)."""
    from sqlalchemy import select

    from app.models.worlds import GardenWorld
    from app.services.achievements import rule_text

    worlds = db.scalars(select(GardenWorld).order_by(GardenWorld.order, GardenWorld.id))
    return [{"theme": w.theme, "title": w.title, "open": not w.unlock_rule,
             "hint": rule_text(w.unlock_rule)} for w in worlds]  # fmt: skip


VALLEY_DEMO_STREAK = 47  # landing counter "47 дней активности подряд (демо)"


def _landing_valley(db) -> list[dict]:
    """Territories of landing section 7 with their thresholds; open = reached by the demo streak."""
    from sqlalchemy import select

    from app.models.valley import GameWorld, Territory
    from app.services.valley import threshold

    query = (select(Territory).join(GameWorld).where(GameWorld.is_active)
             .order_by(GameWorld.order, Territory.order, Territory.id))  # fmt: skip
    rows = []
    for t in db.scalars(query):
        days = threshold(t.unlock_rule) or 0
        rows.append({"title": t.title, "days": days, "background": t.background,
                     "open": days <= VALLEY_DEMO_STREAK})  # fmt: skip
    return rows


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
    ("/garden/inventory/", "pages/inventory.html", "garden"),
    ("/achievements/", "pages/achievements.html", "garden"),
    ("/valley/", "pages/valley.html", "valley"),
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


@router.get("/valley/{territory_id}/")
def territory_page(territory_id: int, request: Request, user: PageUser, db: DbSession):
    """An open territory; a closed one answers 403 with the unlock hint, like the API (spec 5.9)."""
    from app.models.valley import Territory
    from app.services import activity, valley

    territory = db.get(Territory, territory_id)
    if territory is None:
        return not_found(request)
    if territory.id not in valley.opened_ids(db, user):
        streak = activity.current_streak(db, user)
        days, _, note = valley.hint(territory, streak)
        response = render(request, "pages/valley-locked.html", user, active="valley",
                          territory=territory, days=days, hint=note)  # fmt: skip
        response.status_code = 403
        return response
    return render(request, "pages/valley-territory.html", user, active="valley",
                  territory=territory)  # fmt: skip
