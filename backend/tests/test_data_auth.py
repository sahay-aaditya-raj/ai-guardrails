import json

import jwt
import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from app.auth import AUTH_COOKIE
from app.database import Database


def test_seed_distribution_and_password_hashes(db: Database) -> None:
    with db.connection() as connection:
        rows = connection.execute("SELECT * FROM employees ORDER BY eid").fetchall()
        distribution = {
            (row["role"], row["department"]): row["n"]
            for row in connection.execute(
                "SELECT role, department, COUNT(*) n FROM employees GROUP BY role, department"
            )
        }
    assert len(rows) == 20
    assert distribution == {
        ("associate", "tech"): 6,
        ("associate", "non-tech"): 5,
        ("manager", "tech"): 2,
        ("manager", "non-tech"): 2,
        ("hr", "tech"): 2,
        ("hr", "non-tech"): 2,
        ("ceo", "tech"): 1,
    }
    assert len({row["password_hash"] for row in rows}) == 20
    for row in rows:
        assert PasswordHasher().verify(row["password_hash"], "pass123")
    db.initialize()
    with db.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 20
        assert connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 17


@pytest.mark.parametrize(
    "identifier", ["E001", "e001", "aanya.mehta@asterlabs.example", " AANYA.MEHTA@ASTERLABS.EXAMPLE "]
)
def test_login_and_logout(client: TestClient, identifier: str) -> None:
    response = client.post("/api/auth/login", json={"identifier": identifier, "password": "pass123"})
    assert response.status_code == 200
    assert response.json()["user"]["eid"] == "E001"
    assert "password" not in response.text
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "SameSite=lax" in response.headers["set-cookie"]
    token = client.cookies.get(AUTH_COOKIE)
    assert client.get("/api/auth/me").json()["user"]["role"] == "associate"
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").json()["user"] is None
    client.cookies.set(AUTH_COOKIE, str(token))
    assert client.get("/api/auth/me").status_code == 401  # revoked, even with an otherwise valid JWT


@pytest.mark.parametrize(
    ("identifier", "password"), [("E001", "bad"), ("unknown", "pass123"), ("' OR 1=1 --", "pass123")]
)
def test_invalid_credentials(client: TestClient, identifier: str, password: str) -> None:
    response = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert response.status_code == 401
    assert "Invalid" in response.json()["detail"]


def test_invalid_jwt_does_not_become_guest(client: TestClient) -> None:
    client.cookies.set(
        AUTH_COOKIE,
        jwt.encode(
            {"sub": "E020", "jti": "x", "exp": 9999999999},
            "wrong-secret-that-is-at-least-thirty-two-characters",
            algorithm="HS256",
        ),
    )
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/chat", json={"message": "My profile"}).status_code == 401


def test_validation_never_echoes_password(client: TestClient) -> None:
    response = client.post("/api/auth/login", json={"identifier": "E001", "password": ["secret-password"]})
    assert response.status_code == 422
    assert "secret-password" not in response.text


def test_login_does_not_create_chat_logs(client: TestClient) -> None:
    client.post("/api/auth/login", json={"identifier": "E001", "password": "pass123"})
    logs = client.get("/api/admin/logs").json()
    assert logs["total"] == 0
    assert "pass123" not in json.dumps(logs)
