"""Application settings, read from the environment and the .env file (pydantic-settings)."""

from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        # the shared .env still holds the Django variables (DEBUG, ...)
        extra="ignore",
    )

    SECRET_KEY: str
    DATABASE_URL: str = "postgresql+psycopg://bloom:bloom@localhost:5437/bloom_dev"
    TEST_DATABASE_URL: str = "postgresql+psycopg://bloom:bloom@localhost:5437/bloom_test"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    RESET_AFTER_DAYS: int = 7
    # timestamps are stored in UTC; "today", overdue tasks and streaks use this zone
    TIME_ZONE: str = "Asia/Dushanbe"

    # Secure flag of the auth cookies; turn on in production (HTTPS)
    COOKIE_SECURE: bool = False

    MEDIA_DIR: Path = BASE_DIR / "media"
    MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024

    @field_validator("DATABASE_URL", "TEST_DATABASE_URL")
    @classmethod
    def psycopg_driver(cls, value: str) -> str:
        """Hosting services (Render, Railway) give postgres:// URLs; SQLAlchemy needs the driver."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @field_validator("TIME_ZONE")
    @classmethod
    def known_time_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"Unknown TIME_ZONE: {value}") from error
        return value

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.TIME_ZONE)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
