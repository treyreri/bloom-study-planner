"""
Test fixtures (spec §7): the PostgreSQL database bloom_test, tables created once per run
and emptied before every test, a TestClient and two users A and B with tokens.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from pwdlib.hashers.bcrypt import BcryptHasher
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app import models  # noqa: F401
from app.core import security
from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import create_access_token
from app.main import app
from app.models.user import User
from app.schemas.user import UserCreate
from app.services import users as user_service

test_engine = create_engine(settings.TEST_DATABASE_URL, pool_pre_ping=True)
TestingSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

PASSWORD = "sakura-2026"

# cheap bcrypt in tests only (production keeps the default cost)
security.password_hash = PasswordHash((BcryptHasher(rounds=4),))


@pytest.fixture(scope="session", autouse=True)
def _schema() -> Iterator[None]:
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)
    yield
    Base.metadata.drop_all(test_engine)


@pytest.fixture(autouse=True)
def _clean_tables() -> None:
    """Empty every table before each test (DELETE is much faster than TRUNCATE on small tables)."""
    with test_engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())


@pytest.fixture(autouse=True)
def _media_in_tmp(tmp_path, monkeypatch) -> None:
    """Uploads and the demo photo of seed_demo go to a temporary folder, never to media/."""
    monkeypatch.setattr(settings, "MEDIA_DIR", tmp_path / "media")


@pytest.fixture
def db() -> Iterator[Session]:
    session = TestingSession()
    yield session
    session.close()


@pytest.fixture
def client() -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def make_user(db: Session, username: str) -> User:
    data = UserCreate(
        username=username, email=f"{username}@example.com", password=PASSWORD, password2=PASSWORD
    )
    return user_service.create_user(db, data)


def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.fixture
def user_a(db: Session) -> User:
    return make_user(db, "alice")


@pytest.fixture
def user_b(db: Session) -> User:
    return make_user(db, "bella")


@pytest.fixture
def headers_a(user_a: User) -> dict[str, str]:
    return auth(user_a)


@pytest.fixture
def headers_b(user_b: User) -> dict[str, str]:
    return auth(user_b)


@pytest.fixture
def reference(db: Session) -> None:
    """Reference tables from scripts/demo.json: seasons, flowers, quotes."""
    from scripts.seed_demo import load_reference

    load_reference(db)
