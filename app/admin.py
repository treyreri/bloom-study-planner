"""SQLAdmin at /admin: users and reference tables. Only users with is_admin can sign in."""

from fastapi import FastAPI
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request

from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.models.garden import Flower, Season
from app.models.planner import Quote
from app.models.user import Profile, User
from app.models.writing import Prompt
from app.services import users as user_service

SESSION_KEY = "admin_user_id"


class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        with SessionLocal() as db:
            user = user_service.authenticate(
                db, str(form.get("username", "")), str(form.get("password", ""))
            )
        if user is None or not user.is_admin:
            return False
        request.session[SESSION_KEY] = user.id
        return True

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        user_id = request.session.get(SESSION_KEY)
        if user_id is None:
            return False
        with SessionLocal() as db:
            user = db.get(User, user_id)
            return bool(user and user.is_admin)


class UserAdmin(ModelView, model=User):
    name = "Пользователь"
    name_plural = "Пользователи"
    column_list = [User.id, User.username, User.email, User.is_admin, User.created_at]
    column_searchable_list = [User.username, User.email]
    form_excluded_columns = [User.hashed_password, User.profile, User.created_at]
    can_create = False  # users sign up themselves or via scripts.create_admin


class ProfileAdmin(ModelView, model=Profile):
    name = "Профиль"
    name_plural = "Профили"
    column_list = [
        Profile.id,
        Profile.user,
        Profile.display_name,
        Profile.accent_color,
        Profile.last_active_at,
    ]
    can_create = False


class QuoteAdmin(ModelView, model=Quote):
    name = "Цитата дня"
    name_plural = "Цитаты дня"
    column_list = [Quote.id, Quote.text, Quote.author]


class SeasonAdmin(ModelView, model=Season):
    name = "Сезон"
    name_plural = "Сезоны"
    column_list = [Season.id, Season.name, Season.start_month, Season.end_month]


class FlowerAdmin(ModelView, model=Flower):
    name = "Цветок"
    name_plural = "Цветы"
    column_list = [Flower.order, Flower.code, Flower.title, Flower.season]
    column_default_sort = [(Flower.order, False)]


class PromptAdmin(ModelView, model=Prompt):
    """The shared Writing set (owner empty) and users' own prompts. Letters are never here."""

    name = "Вопрос Writing"
    name_plural = "Вопросы Writing"
    column_list = [Prompt.id, Prompt.locale, Prompt.genre, Prompt.question, Prompt.owner_id]
    column_searchable_list = [Prompt.question]
    form_columns = [Prompt.locale, Prompt.genre, Prompt.question]


def setup_admin(app: FastAPI) -> Admin:
    admin = Admin(
        app,
        engine,
        title="Mooni — администрирование",
        authentication_backend=AdminAuth(secret_key=settings.SECRET_KEY),
    )
    for view in (UserAdmin, ProfileAdmin, QuoteAdmin, SeasonAdmin, FlowerAdmin, PromptAdmin):
        admin.add_view(view)
    return admin
