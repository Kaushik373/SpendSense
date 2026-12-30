"""Login, logout, /me and the auth guard on money endpoints."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import SESSION_COOKIE
from tests.api.conftest import EMAIL, PASSWORD


@pytest.mark.usefixtures("user_exists")
def test_login_sets_httponly_cookie(api: TestClient) -> None:
    response = api.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["token"]
    set_cookie = response.headers["set-cookie"].lower()
    assert set_cookie.startswith(f"{SESSION_COOKIE}=")
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie


@pytest.mark.usefixtures("user_exists")
@pytest.mark.parametrize(
    ("email", "password"), [(EMAIL, "wrong password!"), ("nobody@example.com", PASSWORD)]
)
def test_bad_login_is_401_with_same_message(api: TestClient, email: str, password: str) -> None:
    response = api.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong email or password"}
    assert "set-cookie" not in response.headers


def test_me(logged_in: TestClient) -> None:
    assert logged_in.get("/api/auth/me").json() == {"id": 1, "email": EMAIL}


@pytest.mark.parametrize(
    "path", ["/api/auth/me", "/api/accounts", "/api/categories", "/api/transactions"]
)
def test_money_endpoints_need_login(api: TestClient, path: str) -> None:
    response = api.get(path)
    assert response.status_code == 401
    assert response.json() == {"detail": "Please log in"}


def test_forged_cookie_is_rejected(api: TestClient) -> None:
    api.cookies.set(SESSION_COOKIE, "not-a-real-token")
    assert api.get("/api/auth/me").status_code == 401


def test_logout_clears_cookie(logged_in: TestClient) -> None:
    response = logged_in.post("/api/auth/logout")
    assert response.status_code == 204
    assert logged_in.get("/api/auth/me").status_code == 401
