"""Pydantic schemas for users, auth and the profile."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

AccentColor = Literal["pink", "lavender", "peach"]

USERNAME_RE = re.compile(r"^[\w.@+-]+$")
MIN_PASSWORD_LENGTH = 8


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=150, examples=["anna"])
    email: EmailStr = Field(examples=["anna@example.com"])
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128, examples=["sakura-2026"])
    password2: str = Field(examples=["sakura-2026"])

    @field_validator("username")
    @classmethod
    def username_chars(cls, value: str) -> str:
        if not USERNAME_RE.match(value):
            raise ValueError("Имя пользователя: только буквы, цифры и символы . @ + - _")
        return value

    @model_validator(mode="after")
    def check_passwords(self) -> "UserCreate":
        # ported from Django's password validators (accounts/serializers.py)
        if self.password != self.password2:
            raise ValueError("Пароли не совпадают.")
        if self.password.isdigit():
            raise ValueError("Пароль не может состоять только из цифр.")
        lowered = self.password.lower()
        if self.username.lower() in lowered or lowered in self.email.lower():
            raise ValueError("Пароль слишком похож на имя пользователя или email.")
        return self


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=128, examples=["sakura-2026"])
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128, examples=["moon-2027"])
    password2: str = Field(examples=["moon-2027"])

    @model_validator(mode="after")
    def check_passwords(self) -> "PasswordChange":
        # same rules as registration; similarity to username/email is checked in the service
        if self.password != self.password2:
            raise ValueError("Пароли не совпадают.")
        if self.password.isdigit():
            raise ValueError("Пароль не может состоять только из цифр.")
        return self


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    is_admin: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileUpdate(BaseModel):
    """All fields optional (PATCH)."""

    display_name: str | None = Field(default=None, max_length=150)
    accent_color: AccentColor | None = None
    semester_goal: str | None = Field(default=None, max_length=2000)


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    is_admin: bool
    display_name: str
    avatar_url: str | None
    accent_color: AccentColor
    semester_goal: str
    last_active_at: datetime | None
