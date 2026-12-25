"""The current user's profile."""

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, status

from app.core.deps import CurrentUser, DbSession
from app.schemas.user import AccentColor, PasswordChange, ProfileRead, ProfileUpdate
from app.services import users as user_service

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=ProfileRead, summary="Свой профиль")
def read_profile(user: CurrentUser):
    return user.profile


@router.patch("", response_model=ProfileRead, summary="Изменить профиль (multipart, аватар — файл)")
async def update_profile(
    user: CurrentUser,
    db: DbSession,
    display_name: Annotated[str | None, Form(max_length=150)] = None,
    accent_color: Annotated[AccentColor | None, Form()] = None,
    semester_goal: Annotated[str | None, Form(max_length=2000)] = None,
    avatar: Annotated[UploadFile | None, File(description="JPEG, PNG или WebP, до 5 МБ")] = None,
):
    sent = {
        "display_name": display_name,
        "accent_color": accent_color,
        "semester_goal": semester_goal,
    }
    data = ProfileUpdate(**{key: value for key, value in sent.items() if value is not None})
    return await user_service.update_profile(db, user.profile, data, avatar)


@router.post(
    "/password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Сменить пароль (нужен текущий пароль)",
)
def change_password(data: PasswordChange, user: CurrentUser, db: DbSession):
    user_service.change_password(db, user, data)
