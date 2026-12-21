import subprocess
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from main import app
from utils.limiter import limiter


@pytest.fixture(scope="session", autouse=True)
def migrated_db() -> None:
    # real postgres, real schema; ENV_FILE=.env.test picks the test database
    subprocess.run(["alembic", "upgrade", "head"], check=True, capture_output=True)


@pytest.fixture(autouse=True)
def reset_rate_limits() -> None:
    limiter.reset()


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


def signup_and_login(client: TestClient) -> dict[str, str]:
    email = f"t-{uuid.uuid4().hex[:10]}@example.com"
    body = {
        "email": email,
        "first_name": "Te",
        "last_name": "St",
        "password": "pw123456",
    }
    assert client.post("/api/auth/signup", json=body).status_code == 201
    res = client.post("/api/auth/login", json={"email": email, "password": "pw123456"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access']}"}


@pytest.fixture
def auth(client: TestClient) -> dict[str, str]:
    client.cookies.clear()
    return signup_and_login(client)
