"""Registration, login and profile logic."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import Profile, User
from app.schemas.user import PasswordChange, ProfileUpdate, UserCreate
from app.services import files

LAST_ACTIVE_INTERVAL = timedelta(hours=1)


def create_user(db: Session, data: UserCreate, *, is_admin: bool = False) -> User:
    """A new User together with its Profile. Duplicate username or email → 400."""
    taken = db.scalar(
        select(User).where(
            or_(
                func.lower(User.username) == data.username.lower(),
                func.lower(User.email) == data.email.lower(),
            )
        )
    )
    if taken is not None:
        field = "именем" if taken.username.lower() == data.username.lower() else "email"
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, detail=f"Пользователь с таким {field} уже существует."
        )
    user = User(
        username=data.username,
        email=data.email.lower(),
        hashed_password=hash_password(data.password),
        is_admin=is_admin,
    )
    user.profile = Profile()
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, login: str, password: str) -> User | None:
    """User by username or email (case-insensitive) with a matching password."""
    user = db.scalar(
        select(User).where(
            or_(func.lower(User.username) == login.lower(), func.lower(User.email) == login.lower())
        )
    )
    if user is None or not verify_password(password, user.hashed_password):
        return None
    return user


def change_password(db: Session, user: User, data: PasswordChange) -> None:
    """Checks the current password, then stores the new one (same rules as registration)."""
    if not verify_password(data.current_password, user.hashed_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Текущий пароль указан неверно.")
    lowered = data.password.lower()
    if user.username.lower() in lowered or (user.email and lowered in user.email.lower()):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Пароль слишком похож на имя пользователя или email.",
        )
    user.hashed_password = hash_password(data.password)
    db.commit()


def touch_last_active(db: Session, user: User) -> None:
    """Update Profile.last_active_at at most once an hour (used only by Gentle Reset).

    After a break it is left as it is until the Gentle Reset wizard is finished or skipped.
    """
    from app.services.reset import is_break

    profile = user.profile
    if profile is None:
        return
    now = datetime.now(UTC)
    if is_break(profile.last_active_at, now):
        return
    if profile.last_active_at is None or now - profile.last_active_at >= LAST_ACTIVE_INTERVAL:
        profile.last_active_at = now
        db.commit()


async def update_profile(
    db: Session, profile: Profile, data: ProfileUpdate, avatar: UploadFile | None
) -> Profile:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    if avatar is not None:
        new_path = await files.save_image(avatar, "avatars")
        files.delete(profile.avatar)
        profile.avatar = new_path
    db.commit()
    db.refresh(profile)
    return profile
