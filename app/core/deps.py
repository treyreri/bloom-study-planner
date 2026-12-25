"""Shared dependencies: current user (Bearer header or cookie + CSRF) and ownership checks."""

from typing import Annotated, TypeVar

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import Base, get_db
from app.core.security import (
    ACCESS_COOKIE,
    CSRF_COOKIE,
    CSRF_HEADER,
    csrf_tokens_match,
    decode_access_token,
)
from app.models.user import User
from app.services import users as user_service

# auto_error=False: without the header we still try the HttpOnly cookie of the website
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

DbSession = Annotated[Session, Depends(get_db)]


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Требуется вход в систему.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    request: Request,
    db: DbSession,
    bearer_token: Annotated[str | None, Depends(oauth2_scheme)],
) -> User:
    """
    The user from `Authorization: Bearer` (API, Swagger)
    or from the `access_token` cookie (website).
    Cookie-authenticated POST/PATCH/DELETE must repeat the `csrf_token` cookie in `X-CSRF-Token`.
    """
    token = bearer_token
    via_cookie = False
    if not token:
        token = request.cookies.get(ACCESS_COOKIE)
        via_cookie = True
    if not token:
        raise _unauthorized()

    user_id = decode_access_token(token)
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise _unauthorized()

    if via_cookie and request.method not in SAFE_METHODS:
        if not csrf_tokens_match(
            request.cookies.get(CSRF_COOKIE), request.headers.get(CSRF_HEADER)
        ):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Неверный CSRF-токен.")

    user_service.touch_last_active(db, user)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

ModelT = TypeVar("ModelT", bound=Base)


def get_owned_or_404(db: Session, model: type[ModelT], obj_id: int, user: User) -> ModelT:
    """The object if it belongs to the user; otherwise 404, so other users' ids are not revealed."""
    obj = db.get(model, obj_id)
    if obj is None or getattr(obj, "user_id", None) != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Не найдено.")
    return obj


# --- HTML pages ------------------------------------------------------------------------


class LoginRequired(Exception):
    """Raised by require_user_page; main.py turns it into a redirect to /login/."""

    def __init__(self, next_url: str) -> None:
        self.next_url = next_url


def _user_from_cookie(request: Request, db: Session) -> User | None:
    token = request.cookies.get(ACCESS_COOKIE)
    user_id = decode_access_token(token) if token else None
    return db.get(User, user_id) if user_id is not None else None


def require_user_page(request: Request, db: DbSession) -> User:
    """The signed-in user of an HTML page; without a valid cookie → redirect to /login/."""
    user = _user_from_cookie(request, db)
    if user is None:
        raise LoginRequired(request.url.path)
    user_service.touch_last_active(db, user)
    return user


def optional_page_user(request: Request, db: DbSession) -> User | None:
    return _user_from_cookie(request, db)


PageUser = Annotated[User, Depends(require_user_page)]
MaybePageUser = Annotated[User | None, Depends(optional_page_user)]
