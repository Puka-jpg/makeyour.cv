from fastapi.testclient import TestClient

import dependencies.auth_dependencies.auth as auth_mod
from settings import settings
from utils.constants import AI_IP_RATE_LIMIT, REFRESH_RATE_LIMIT


def _limit(rule: str) -> int:
    return int(rule.split("/")[0])


def test_access_token_dies_at_logout(client: TestClient, auth):
    assert client.get("/api/profile", headers=auth).status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/profile", headers=auth).status_code == 401


def test_old_access_token_dies_after_refresh(client: TestClient, auth):
    new = client.post("/api/auth/refresh").json()["access"]
    assert client.get("/api/profile", headers=auth).status_code == 401
    fresh = {"Authorization": f"Bearer {new}"}
    assert client.get("/api/profile", headers=fresh).status_code == 200


def test_unknown_email_still_checks_a_password(client: TestClient, monkeypatch):
    # same work for unknown and known emails, so timing cannot list accounts
    calls = []
    real = auth_mod.verify_password

    def counted(hashed: str, plain: str) -> bool:
        calls.append(1)
        return real(hashed, plain)

    monkeypatch.setattr(auth_mod, "verify_password", counted)
    res = client.post(
        "/api/auth/login", json={"email": "ghost@example.com", "password": "x" * 9}
    )
    assert res.status_code == 401
    assert calls == [1]


def test_direct_calls_need_the_proxy_secret(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "PROXY_SECRET", "s3cret")
    assert client.get("/api/profile").status_code == 403
    assert (
        client.get("/api/profile", headers={"X-Proxy-Secret": "nope"}).status_code
        == 403
    )
    passed = client.get("/api/profile", headers={"X-Proxy-Secret": "s3cret"})
    assert passed.status_code == 401  # through the gate, now needs a login
    # host health checks and the keepalive ping carry no secret
    assert client.get("/healthz").status_code == 200


def test_refresh_is_rate_limited(client: TestClient, auth):
    codes = [
        client.post("/api/auth/refresh").status_code
        for _ in range(_limit(REFRESH_RATE_LIMIT) + 1)
    ]
    assert codes[-1] == 429


def test_ai_calls_are_capped_per_ip(client: TestClient, auth, monkeypatch):
    # many free accounts from one place must not drain the site's daily AI
    monkeypatch.setattr(settings, "AI_DAILY_LIMIT", 1000)
    codes = [
        client.post(
            "/api/ai/tailor", headers=auth, json={"job_description": "x" * 60}
        ).status_code
        for _ in range(_limit(AI_IP_RATE_LIMIT) + 1)
    ]
    assert codes[-1] == 429
