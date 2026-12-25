"""users: User and its 1:1 Profile (spec §4)."""

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

ACCENT_COLORS = ("pink", "lavender", "peach")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    username: Mapped[str] = mapped_column(String(150), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    profile: Mapped["Profile"] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    def __str__(self) -> str:
        return self.username


class Profile(Base):
    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint(
            "accent_color IN ('pink', 'lavender', 'peach')", name="accent_color_allowed"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    # not in spec §4: §3.1 mentions a name, see docs/MIGRATION_PLAN.md
    display_name: Mapped[str] = mapped_column(String(150), default="", server_default="")
    avatar: Mapped[str | None] = mapped_column(String(255))  # path inside media/
    accent_color: Mapped[str] = mapped_column(String(20), default="pink", server_default="pink")
    semester_goal: Mapped[str] = mapped_column(Text, default="", server_default="")
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates="profile")

    @property
    def username(self) -> str:
        return self.user.username

    @property
    def email(self) -> str:
        return self.user.email

    @property
    def is_admin(self) -> bool:
        return self.user.is_admin

    @property
    def avatar_url(self) -> str | None:
        return f"/media/{self.avatar}" if self.avatar else None

    def __str__(self) -> str:
        return f"Профиль {self.user.username}" if self.user else "Профиль"
