"""Registration, login (JWT) and logout."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.config import settings
from app.core.deps import DbSession
from app.core.security import ACCESS_COOKIE, CSRF_COOKIE, create_access_token, new_csrf_token
from app.schemas.user import Token, UserCreate, UserRead
from app.services import users as user_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация (создаёт User + Profile)",
)
def register(data: UserCreate, db: DbSession):
    return user_service.create_user(db, data)


@router.post("/login", response_model=Token, summary="Вход: access_token + HttpOnly-cookie")
def login(
    response: Response,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: DbSession,
):
    """`username` accepts a username or an email. Works with the Authorize button in Swagger."""
    user = user_service.authenticate(db, form.username, form.password)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail="Неверное имя пользователя или пароль.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(user.id)
    max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    common = {"max_age": max_age, "samesite": "lax", "secure": settings.COOKIE_SECURE, "path": "/"}
    response.set_cookie(ACCESS_COOKIE, token, httponly=True, **common)
    # readable by api.js, which repeats it in the X-CSRF-Token header (double submit)
    response.set_cookie(CSRF_COOKIE, new_csrf_token(), httponly=False, **common)
    return Token(access_token=token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Выход: удаляет cookie")
def logout(response: Response):
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
