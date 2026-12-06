from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_read_note(client: TestClient, note_payload: dict) -> None:
    created = client.post("/api/v1/notes", json=note_payload)
    assert created.status_code == 201
    body = created.json()
    assert body["client_id"] == note_payload["client_id"]
    assert body["weather"]["weather"][0]["description"] == "ясно"

    fetched = client.get(f"/api/v1/notes/{note_payload['client_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["location"] == "Озеро Сенеж"
    assert fetched.json()["fish"] == "Щука"
    assert fetched.json()["fish_count"] == 2
    assert fetched.json()["length_cm"] == 45
    assert fetched.json()["weight_kg"] == 3.75

    by_date = client.get("/api/v1/notes", params={"date": "2026-12-01"})
    assert by_date.status_code == 200
    assert len(by_date.json()) == 1

    empty = client.get("/api/v1/notes", params={"date": "2020-01-01"})
    assert empty.json() == []


def test_missing_note_returns_404(client: TestClient) -> None:
    assert client.get("/api/v1/notes/unknown").status_code == 404


def test_invalid_date_is_rejected(client: TestClient, note_payload: dict) -> None:
    note_payload["date"] = "01.12.2026"
    response = client.post("/api/v1/notes", json=note_payload)
    assert response.status_code == 422


def test_invalid_catch_values_are_rejected(client: TestClient, note_payload: dict) -> None:
    note_payload["fish_count"] = -1
    assert client.post("/api/v1/notes", json=note_payload).status_code == 422

    note_payload["fish_count"] = 1
    note_payload["weight_kg"] = -0.5
    assert client.post("/api/v1/notes", json=note_payload).status_code == 422

    note_payload["weight_kg"] = 1.0
    note_payload["length_cm"] = -1
    assert client.post("/api/v1/notes", json=note_payload).status_code == 422


def test_upsert_by_client_id_is_idempotent(client: TestClient, note_payload: dict) -> None:
    assert client.post("/api/v1/notes", json=note_payload).status_code == 201
    note_payload["location"] = "Река Сестра"
    assert client.post("/api/v1/notes", json=note_payload).status_code == 201

    notes = client.get("/api/v1/notes").json()
    assert len(notes) == 1
    assert notes[0]["location"] == "Река Сестра"


def test_sync_accepts_notes_and_returns_all(client: TestClient, note_payload: dict) -> None:
    second = dict(note_payload)
    second["client_id"] = "22222222-2222-2222-2222-222222222222"
    second["date"] = "2026-12-02"

    response = client.post(
        "/api/v1/notes/sync",
        json={"notes": [note_payload, second]},
    )
    assert response.status_code == 200
    body = response.json()
    assert sorted(body["accepted"]) == sorted([note_payload["client_id"], second["client_id"]])
    assert len(body["notes"]) == 2
    assert body["notes"][0]["date"] == "2026-12-01"

    # Повторная синхронизация не создаёт дубликаты.
    again = client.post(
        "/api/v1/notes/sync",
        json={"notes": [note_payload]},
    ).json()
    assert len(again["notes"]) == 2

    # Изменение приходит на сервер и возвращается клиенту.
    note_payload["bait"] = "Червь"
    updated = client.post(
        "/api/v1/notes/sync",
        json={"notes": [note_payload]},
    ).json()
    assert len(updated["notes"]) == 2
    assert updated["notes"][0]["bait"] == "Червь"


def test_note_endpoints_require_a_session(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/v1/notes").status_code == 401


def test_deleted_note_is_hidden_and_sent_back_as_tombstone(
    client: TestClient, note_payload: dict
) -> None:
    assert client.post("/api/v1/notes", json=note_payload).status_code == 201

    response = client.post(
        "/api/v1/notes/sync", json={"notes": [{**note_payload, "deleted": True}]}
    )
    assert response.status_code == 200
    assert client.get("/api/v1/notes").json() == []
    assert client.get(f"/api/v1/notes/{note_payload['client_id']}").status_code == 404
    assert [note["deleted"] for note in response.json()["notes"]] == [True]
