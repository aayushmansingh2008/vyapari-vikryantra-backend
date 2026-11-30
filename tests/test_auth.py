
from datetime import datetime, timedelta, timezone

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import User, UserSession
from app.rate_limit import limiter


TRUSTED_HEADERS = {
    "Origin": "http://127.0.0.1:8000"
}

TEST_USERNAME = "test_customer"
TEST_PASSWORD = "SecureTest123!"


@pytest.fixture
def client(tmp_path):
    database_file = tmp_path / "test_auth.db"

    engine = create_engine(
        f"sqlite:///{database_file}",
        connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(
        bind=engine,
        expire_on_commit=False
    )

    def override_get_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    # Disable shared in-memory rate limiting for these
    # functional tests to prevent cross-test interference.
    previous_limiter_state = limiter.enabled
    limiter.enabled = False

    try:
        with TestClient(
            app,
            headers=TRUSTED_HEADERS
        ) as test_client:
            yield test_client, TestingSession

    finally:
        app.dependency_overrides.clear()
        limiter.enabled = previous_limiter_state
        engine.dispose()


def register(api, username=TEST_USERNAME):
    return api.post(
        "/auth/register",
        json={
            "username": username,
            "password": TEST_PASSWORD
        }
    )


def login(api, username=TEST_USERNAME,
          password=TEST_PASSWORD):
    return api.post(
        "/auth/login",
        json={
            "username": username,
            "password": password
        }
    )


# REGISTRATION

def test_registration(client):
    api, SessionLocal = client

    response = register(api)

    assert response.status_code == 201
    assert response.json()["username"] == TEST_USERNAME
    assert "password_hash" not in response.json()

    with SessionLocal() as db:
        user = db.scalar(select(User))

        assert user is not None
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != TEST_PASSWORD


# DUPLICATE USERNAMES

def test_duplicate_username(client):
    api, _ = client

    assert register(api).status_code == 201
    assert register(api).status_code == 409


# CASE-INSENSITIVE USERNAMES

def test_case_insensitive_username(client):
    api, _ = client

    first = register(api, "TEST_CUSTOMER")
    second = register(api, "test_customer")

    assert first.status_code == 201
    assert first.json()["username"] == "test_customer"
    assert second.status_code == 409


# INVALID REGISTRATION

def test_invalid_registration(client):
    api, _ = client

    response = api.post(
        "/auth/register",
        json={
            "username": "ab",
            "password": "123"
        }
    )

    assert response.status_code == 422


# LOGIN AND LOGOUT

def test_login_logout(client):
    api, _ = client

    register(api)

    response = login(api)

    assert response.status_code == 200
    assert "session_token" in api.cookies
    assert "httponly" in (
        response.headers["set-cookie"].lower()
    )

    account = api.get("/auth/me")

    assert account.status_code == 200
    assert account.json()["username"] == TEST_USERNAME

    logout = api.post("/auth/logout")

    assert logout.status_code == 200

    after_logout = api.get("/auth/me")

    assert after_logout.status_code == 401


# INVALID CREDENTIALS

def test_invalid_login(client):
    api, _ = client

    register(api)

    wrong_password = login(
        api,
        password="WrongPassword123!"
    )

    unknown_user = login(
        api,
        username="unknown_customer"
    )

    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401

    assert (
        wrong_password.json()["detail"]
        == unknown_user.json()["detail"]
    )


# EXPIRED SESSIONS

def test_expired_session(client):
    api, SessionLocal = client

    register(api)

    response = login(api)
    assert response.status_code == 200

    with SessionLocal() as db:
        session = db.scalar(select(UserSession))

        assert session is not None

        session.expires_at = (
            datetime.now(timezone.utc)
            - timedelta(hours=1)
        )

        db.commit()

    response = api.get("/auth/me")

    assert response.status_code == 401


# UNAUTHENTICATED ACCESS

def test_protected_endpoint(client):
    api, _ = client

    response = api.get("/auth/me")

    assert response.status_code == 401


# CSRF ORIGIN VERIFICATION

def test_csrf_rejection(client):
    api, _ = client

    response = api.post(
        "/auth/logout",
        headers={
            "Origin": "https://evil.example"
        }
    )

    assert response.status_code == 403
