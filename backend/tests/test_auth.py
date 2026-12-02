from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import _session_is_active, _token_hash
from app.models import User, UserSession


def test_register_login_logout_and_session_check(client: TestClient) -> None:
    registered = client.post(
        "/api/v1/auth/register",
        json={"name": "Ира", "email": "ira@example.test", "password": "password123"},
    )
    assert registered.status_code == 201
    body = registered.json()
    assert "token" in body
    assert "password" not in body
    from conftest import TestingSessionLocal

    with TestingSessionLocal() as session:
        user = session.scalar(select(User).where(User.email == "ira@example.test"))
        assert user is not None
        stored = session.scalar(select(UserSession).where(UserSession.user_id == user.id))
        assert stored is not None
        assert _session_is_active(stored)
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['token']}"}).json()[
            "email"
        ]
        == "ira@example.test"
    )

    login = client.post(
        "/api/v1/auth/login", json={"email": "IRA@example.test", "password": "password123"}
    )
    assert login.status_code == 200
    assert (
        client.post(
            "/api/v1/auth/login", json={"email": "ira@example.test", "password": "bad-password"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/logout", headers={"Authorization": f"Bearer {body['token']}"}
        ).status_code
        == 204
    )
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {body['token']}"}
        ).status_code
        == 401
    )


def test_notes_are_isolated_between_users(client: TestClient, note_payload: dict) -> None:
    user_a = client.headers["Authorization"]
    assert client.post("/api/v1/notes", json=note_payload).status_code == 201
    user_b = client.post(
        "/api/v1/auth/register",
        json={"name": "Б", "email": "b@example.test", "password": "password123"},
    ).json()["token"]
    client.headers["Authorization"] = f"Bearer {user_b}"
    assert client.get("/api/v1/notes").json() == []
    assert client.get(f"/api/v1/notes/{note_payload['client_id']}").status_code == 404
    changed = dict(note_payload, location="чужая правка")
    response = client.post("/api/v1/notes/sync", json={"notes": [changed]})
    assert response.status_code == 200
    assert len(response.json()["notes"]) == 1
    client.headers["Authorization"] = user_a
    assert (
        client.get(f"/api/v1/notes/{note_payload['client_id']}").json()["location"] == "Озеро Сенеж"
    )


def test_invalid_token_cannot_access_notes(client: TestClient) -> None:
    response = client.get("/api/v1/notes", headers={"Authorization": "Bearer invalid-token"})
    assert response.status_code == 401


def test_expired_token_cannot_access_notes(client: TestClient, note_payload: dict) -> None:
    token = client.headers["Authorization"][7:]
    assert client.post("/api/v1/notes", json=note_payload).status_code == 201
    from conftest import TestingSessionLocal

    with TestingSessionLocal() as session:
        stored = session.scalar(
            select(UserSession).where(UserSession.token_hash == _token_hash(token))
        )
        assert stored is not None
        stored.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert client.get("/api/v1/notes", headers=headers).status_code == 401
