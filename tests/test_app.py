"""Swagger, ReDoc and the admin login page are reachable."""


def test_docs_and_schema(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    schema = client.get("/openapi.json").json()
    assert "/api/v1/auth/login" in schema["paths"]


def test_admin_requires_login(client):
    response = client.get("/admin/", follow_redirects=False)
    assert response.status_code in (302, 303, 307)
    assert "/admin/login" in response.headers["location"]


def test_hosting_database_url_gets_psycopg_driver():
    from app.core.config import Settings

    settings = Settings(SECRET_KEY="x", DATABASE_URL="postgres://u:p@db.example:5432/bloom")
    assert settings.DATABASE_URL == "postgresql+psycopg://u:p@db.example:5432/bloom"
