"""Registration, login, logout, tokens, CSRF and profile (spec §5.1, §5.10, test 2 of §7)."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.security import ACCESS_COOKIE, CSRF_COOKIE, CSRF_HEADER, create_access_token
from app.models.user import Profile, User
from tests.conftest import PASSWORD

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
LOGOUT = "/api/v1/auth/logout"
PROFILE = "/api/v1/profile"

PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


def register_payload(**extra):
    data = {
        "username": "nina",
        "email": "nina@example.com",
        "password": PASSWORD,
        "password2": PASSWORD,
    }
    return data | extra


# --- registration ---------------------------------------------------------


def test_register_creates_user_and_profile(client, db):
    response = client.post(REGISTER, json=register_payload())
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "nina"
    assert "password" not in body and "hashed_password" not in body
    user = db.scalar(select(User).where(User.username == "nina"))
    assert user.hashed_password != PASSWORD
    assert db.scalar(select(Profile).where(Profile.user_id == user.id)) is not None


@pytest.mark.parametrize(
    "extra",
    [
        {"password2": "other-password"},
        {"password": "12345678", "password2": "12345678"},
        {"password": "short", "password2": "short"},
        {"password": "nina-password", "password2": "nina-password"},
        {"email": "not-an-email"},
        {"username": "bad name!"},
    ],
)
def test_register_validation(client, extra):
    assert client.post(REGISTER, json=register_payload(**extra)).status_code == 422


def test_duplicate_username_or_email_is_400(client, user_a):
    taken_name = register_payload(username="ALICE", email="new@example.com")
    taken_email = register_payload(username="newbie", email="Alice@Example.com")
    assert client.post(REGISTER, json=taken_name).status_code == 400
    assert client.post(REGISTER, json=taken_email).status_code == 400


# --- login / tokens (test 2) ------------------------------------------------


def test_login_returns_token_and_sets_cookies(client, user_a):
    response = client.post(LOGIN, data={"username": "alice", "password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert ACCESS_COOKIE in response.cookies and CSRF_COOKIE in response.cookies
    assert "httponly" in response.headers.get_list("set-cookie")[0].lower()


def test_login_with_email(client, user_a):
    response = client.post(LOGIN, data={"username": "ALICE@example.com", "password": PASSWORD})
    assert response.status_code == 200


def test_wrong_password_gives_401(client, user_a):
    response = client.post(LOGIN, data={"username": "alice", "password": "wrong-pass"})
    assert response.status_code == 401


def test_bearer_token_gives_access(client, headers_a):
    response = client.get(PROFILE, headers=headers_a)
    assert response.status_code == 200
    assert response.json()["username"] == "alice"


def test_no_token_is_401(client):
    assert client.get(PROFILE).status_code == 401


def test_expired_token_is_401(client, user_a):
    expired = create_access_token(user_a.id, expires_delta=timedelta(minutes=-1))
    response = client.get(PROFILE, headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_garbage_token_is_401(client):
    assert client.get(PROFILE, headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401


def test_token_of_deleted_user_is_401(client, db, user_a, headers_a):
    db.delete(user_a)
    db.commit()
    assert client.get(PROFILE, headers=headers_a).status_code == 401


# --- cookie auth and CSRF ---------------------------------------------------


def login_with_cookies(client):
    client.post(LOGIN, data={"username": "alice", "password": PASSWORD})
    return client.cookies.get(CSRF_COOKIE)


def test_cookie_auth_get_works_without_csrf(client, user_a):
    login_with_cookies(client)
    assert client.get(PROFILE).status_code == 200


def test_cookie_auth_patch_requires_csrf_header(client, user_a):
    csrf = login_with_cookies(client)
    assert client.patch(PROFILE, data={"display_name": "Алиса"}).status_code == 403
    bad = client.patch(PROFILE, data={"display_name": "Алиса"}, headers={CSRF_HEADER: "nope"})
    assert bad.status_code == 403
    ok = client.patch(PROFILE, data={"display_name": "Алиса"}, headers={CSRF_HEADER: csrf})
    assert ok.status_code == 200


def test_bearer_patch_needs_no_csrf(client, headers_a):
    response = client.patch(PROFILE, data={"display_name": "Алиса"}, headers=headers_a)
    assert response.status_code == 200


def test_logout_deletes_cookies(client, user_a):
    login_with_cookies(client)
    assert client.post(LOGOUT).status_code == 204
    assert client.get(PROFILE).status_code == 401


# --- profile ----------------------------------------------------------------


def test_profile_update(client, headers_a):
    response = client.patch(
        PROFILE,
        data={"display_name": "Алиса", "accent_color": "lavender", "semester_goal": "Сдать сессию"},
        headers=headers_a,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["display_name"] == "Алиса"
    assert body["accent_color"] == "lavender"
    assert body["semester_goal"] == "Сдать сессию"


def test_profile_rejects_unknown_accent(client, headers_a):
    response = client.patch(PROFILE, data={"accent_color": "black"}, headers=headers_a)
    assert response.status_code == 422


def test_avatar_upload(client, headers_a):
    files = {"avatar": ("me.png", PNG_1PX, "image/png")}
    response = client.patch(PROFILE, files=files, headers=headers_a)
    assert response.status_code == 200
    url = response.json()["avatar_url"]
    assert url.startswith("/media/avatars/") and url.endswith(".png")


def test_avatar_wrong_type_is_rejected(client, headers_a):
    files = {"avatar": ("me.png", b"GIF89a not really png", "image/png")}
    assert client.patch(PROFILE, files=files, headers=headers_a).status_code == 400


def test_avatar_too_big_is_rejected(client, headers_a):
    big = PNG_1PX + b"\0" * (5 * 1024 * 1024)
    files = {"avatar": ("big.png", big, "image/png")}
    assert client.patch(PROFILE, files=files, headers=headers_a).status_code == 400


def test_last_active_is_set_on_request(client, db, user_a, headers_a):
    client.get(PROFILE, headers=headers_a)
    db.expire_all()
    assert db.get(Profile, user_a.profile.id).last_active_at is not None


def test_profile_shows_only_own_data(client, headers_a, headers_b):
    assert client.get(PROFILE, headers=headers_a).json()["username"] == "alice"
    assert client.get(PROFILE, headers=headers_b).json()["username"] == "bella"


PASSWORD_URL = "/api/v1/profile/password"


def test_change_password(client, headers_a):
    data = {"current_password": PASSWORD, "password": "moon-2027!", "password2": "moon-2027!"}
    assert client.post(PASSWORD_URL, json=data, headers=headers_a).status_code == 204
    old = client.post(LOGIN, data={"username": "alice", "password": PASSWORD})
    assert old.status_code == 401
    new = client.post(LOGIN, data={"username": "alice", "password": "moon-2027!"})
    assert new.status_code == 200


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (
            {"current_password": "wrong-pass", "password": "moon-2027!", "password2": "moon-2027!"},
            400,
        ),
        ({"current_password": PASSWORD, "password": "alice-2027", "password2": "alice-2027"}, 400),
        ({"current_password": PASSWORD, "password": "moon-2027!", "password2": "moon-2028!"}, 422),
        (
            {"current_password": PASSWORD, "password": "12345678901", "password2": "12345678901"},
            422,
        ),
        ({"current_password": PASSWORD, "password": "short", "password2": "short"}, 422),
    ],
)
def test_change_password_rules(client, headers_a, data, code):
    assert client.post(PASSWORD_URL, json=data, headers=headers_a).status_code == code
    assert client.post(LOGIN, data={"username": "alice", "password": PASSWORD}).status_code == 200


def test_change_password_needs_login(client):
    data = {"current_password": PASSWORD, "password": "moon-2027!", "password2": "moon-2027!"}
    assert client.post(PASSWORD_URL, json=data).status_code == 401
