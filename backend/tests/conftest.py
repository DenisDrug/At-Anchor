from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_session
from app.main import app
from app.models import Note  # noqa: F401  (регистрация таблицы в metadata)

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture(autouse=True)
def _database() -> Generator[None, None, None]:
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    def override() -> Generator[Session, None, None]:
        with TestingSessionLocal() as session:
            yield session

    app.dependency_overrides[get_session] = override
    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/v1/auth/register",
            json={"name": "Тест", "email": "fixture@example.test", "password": "password123"},
        )
        test_client.headers["Authorization"] = f"Bearer {response.json()['token']}"
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def note_payload() -> dict:
    return {
        "client_id": "11111111-1111-1111-1111-111111111111",
        "date": "2026-12-01",
        "time": "07:30",
        "location": "Озеро Сенеж",
        "tackle": "Фидер",
        "bait": "Кукуруза",
        "groundbait": "Прикормка",
        "description": "Две поклёвки",
        "fish": "Щука",
        "fish_count": 2,
        "length_cm": 45,
        "weight_kg": 3.75,
        "photo": "",
        "video": "",
        "weather": {"weather": [{"description": "ясно"}]},
    }
