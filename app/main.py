"""Mooni (FastAPI) application: API routers, static files, media and SQLAdmin."""

from fastapi import FastAPI, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.admin import setup_admin
from app.core.config import BASE_DIR, settings
from app.core.deps import LoginRequired
from app.core.i18n import COOKIE, current_lang, normalize, server_message
from app.routers.api import api_router
from app.routers.web import pages

app = FastAPI(
    title="Mooni API",
    description=(
        "API планера Mooni. Нажмите **Authorize**, введите имя пользователя и пароль — "
        "Swagger получит токен через `POST /api/v1/auth/login`."
    ),
    version="4.3.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.include_router(api_router)
app.include_router(pages.router)


@app.middleware("http")
async def interface_language(request: Request, call_next):
    """RU / EN from the `lang` cookie (default ru), for templates, services and error messages."""
    token = current_lang.set(normalize(request.cookies.get(COOKIE)))
    try:
        return await call_next(request)
    finally:
        current_lang.reset(token)


@app.middleware("http")
async def revalidate_code(request: Request, call_next):
    """JS modules import each other without a version: make browsers revalidate (ETag) each time."""
    response = await call_next(request)
    if request.url.path.startswith(("/static/js/", "/static/css/")):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(StarletteHTTPException)
async def not_found_page(request: Request, exc: StarletteHTTPException):
    """HTML 404 with the penguin for pages; API, static files and admin keep their errors."""
    path = request.url.path
    if exc.status_code == 404 and not path.startswith(("/api/", "/static/", "/media/", "/admin")):
        return pages.not_found(request)
    if isinstance(exc.detail, str):
        exc.detail = server_message(exc.detail)
    return await http_exception_handler(request, exc)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    """Our own validation texts are Russian; in English they are translated like other errors."""
    private = request.url.path.startswith("/api/v1/letters")
    for error in exc.errors():
        if private:  # never echo letter text back, even the text that was just sent
            error.pop("input", None)
            error.pop("ctx", None)
        msg = str(error.get("msg", ""))
        if msg.startswith("Value error, "):
            error["msg"] = "Value error, " + server_message(msg.removeprefix("Value error, "))
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(LoginRequired)
async def login_required(request: Request, exc: LoginRequired):
    return pages.login_redirect(exc.next_url)


settings.MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")
app.mount("/media", StaticFiles(directory=settings.MEDIA_DIR), name="media")

setup_admin(app)
