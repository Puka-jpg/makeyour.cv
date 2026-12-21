import uuid

from fastapi.testclient import TestClient

from tests.conftest import signup_and_login


def test_login_sets_httponly_cookie_and_returns_only_access(client: TestClient, auth):
    cookie = next(c for c in client.cookies.jar if c.name == "refresh_token")
    assert cookie.has_nonstandard_attr("HttpOnly")
    assert cookie.path == "/api/auth"
    assert client.get("/api/users/me", headers=auth).status_code == 200


def test_missing_or_bad_token_is_401_not_403(client: TestClient):
    assert client.get("/api/users/me").status_code == 401
    bad = {"Authorization": "Bearer junk"}
    assert client.get("/api/users/me", headers=bad).status_code == 401


def test_refresh_rotates_and_old_cookie_dies(client: TestClient, auth):
    old = client.cookies.get("refresh_token", path="/api/auth")
    assert old
    res = client.post("/api/auth/refresh")
    assert res.status_code == 200 and res.json()["access"]
    assert client.cookies.get("refresh_token", path="/api/auth") != old
    client.cookies.set("refresh_token", old, path="/api/auth")
    assert client.post("/api/auth/refresh").status_code == 401


def test_logout_revokes_refresh(client: TestClient, auth):
    cookie = client.cookies.get("refresh_token", path="/api/auth")
    assert cookie
    assert client.post("/api/auth/logout").status_code == 204
    client.cookies.set("refresh_token", cookie, path="/api/auth")
    assert client.post("/api/auth/refresh").status_code == 401


def test_wrong_password_is_401(client: TestClient):
    res = client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": "x"}
    )
    assert res.status_code == 401


def test_education_create_and_update(client: TestClient, auth):
    body = {"institution_name": "KIIT", "degree": "BTech", "start_date": "2020-10-01"}
    res = client.post("/api/education/", headers=auth, json=body)
    assert res.status_code == 201, res.text
    edu_id = res.json()["id"]
    res = client.put(f"/api/education/{edu_id}", headers=auth, json={"grade": "8.6"})
    assert res.status_code == 200, res.text
    assert res.json()["grade"] == "8.6"


def test_signup_rejects_short_password(client: TestClient):
    body = {
        "email": "short@example.com",
        "first_name": "A",
        "last_name": "B",
        "password": "1234567",
    }
    assert client.post("/api/auth/signup", json=body).status_code == 422


def test_email_case_is_one_account(client: TestClient):
    email = f"Case-{uuid.uuid4().hex[:8]}@Example.com"
    body = {"email": email, "first_name": "A", "last_name": "B", "password": "pw123456"}
    assert client.post("/api/auth/signup", json=body).status_code == 201
    again = {**body, "email": email.lower()}
    assert client.post("/api/auth/signup", json=again).status_code == 409
    res = client.post(
        "/api/auth/login", json={"email": email.upper(), "password": "pw123456"}
    )
    assert res.status_code == 200


def test_changing_email_to_a_taken_one_is_409(client: TestClient):
    first = signup_and_login(client)
    second = signup_and_login(client)
    taken = client.get("/api/users/me", headers=first).json()["email"]
    res = client.put("/api/users/me", headers=second, json={"email": taken})
    assert res.status_code == 409


def test_me_never_returns_password_hash(client: TestClient, auth):
    body = client.get("/api/users/me", headers=auth).json()
    assert set(body) == {"id", "email", "first_name", "last_name", "created_at"}
    put = client.put("/api/users/me", headers=auth, json={"username": "New"}).json()
    assert "hashed_password" not in put
