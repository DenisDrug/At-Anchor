import httpx
from fastapi.testclient import TestClient

import app.main as main
from app.config import settings


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self.payload


def test_weather_requires_server_key(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "owm_api_key", "")

    response = client.get("/api/v1/weather", params={"lat": 53.9, "lon": 25.2})
    assert response.status_code == 503


def test_weather_proxies_openweathermap(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "owm_api_key", "server-key")
    calls: dict = {}

    def fake_get(url: str, params: dict, timeout: float) -> FakeResponse:
        calls.update(url=url, params=params, timeout=timeout)
        return FakeResponse(
            {
                "name": "Лида",
                "main": {"temp": -4.4, "pressure": 1020},
                "weather": [{"description": "переменная облачность"}],
            }
        )

    monkeypatch.setattr(main.httpx, "get", fake_get)

    response = client.get("/api/v1/weather", params={"lat": 53.9, "lon": 25.2})
    assert response.status_code == 200
    assert response.json()["name"] == "Лида"
    assert calls["params"]["appid"] == "server-key"
    assert calls["params"]["units"] == "metric"
    assert calls["params"]["lang"] == "ru"


def test_forecast_proxies_openweathermap(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "owm_api_key", "server-key")
    calls: dict = {}

    def fake_get(url: str, params: dict, timeout: float) -> FakeResponse:
        calls.update(url=url, params=params, timeout=timeout)
        return FakeResponse(
            {
                "city": {"name": "Лида"},
                "list": [
                    {
                        "dt_txt": "2026-12-02 12:00:00",
                        "main": {"temp": -2.5},
                        "weather": [{"description": "пасмурно"}],
                    }
                ],
            }
        )

    monkeypatch.setattr(main.httpx, "get", fake_get)

    response = client.get(
        "/api/v1/forecast",
        params={"lat": 53.9, "lon": 25.2, "cnt": 8},
    )
    assert response.status_code == 200
    assert response.json()["city"]["name"] == "Лида"
    assert calls["url"] == main.OWM_FORECAST_URL
    assert calls["params"]["appid"] == "server-key"
    assert calls["params"]["cnt"] == 8
    assert calls["params"]["units"] == "metric"


def test_forecast_requires_server_key(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "owm_api_key", "")

    response = client.get("/api/v1/forecast", params={"lat": 53.9, "lon": 25.2})
    assert response.status_code == 503


def test_forecast_rejects_invalid_count(client: TestClient) -> None:
    response = client.get(
        "/api/v1/forecast",
        params={"lat": 53.9, "lon": 25.2, "cnt": 41},
    )
    assert response.status_code == 422


def test_weather_rejects_invalid_coordinates(client: TestClient) -> None:
    assert client.get("/api/v1/weather", params={"lat": 91, "lon": 0}).status_code == 422
    assert client.get("/api/v1/weather", params={"lat": 0, "lon": 181}).status_code == 422


def test_weather_reports_upstream_failure(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "owm_api_key", "server-key")

    def fake_get(*args, **kwargs):
        raise httpx.HTTPError("upstream down")

    monkeypatch.setattr(main.httpx, "get", fake_get)

    response = client.get("/api/v1/weather", params={"lat": 53.9, "lon": 25.2})
    assert response.status_code == 502


def test_weather_is_available_without_client_token(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr(settings, "api_token", "secret-token")
    monkeypatch.setattr(settings, "owm_api_key", "server-key")
    client.headers.pop("Authorization", None)
    monkeypatch.setattr(
        main.httpx,
        "get",
        lambda *args, **kwargs: FakeResponse({"main": {}}),
    )

    current = client.get("/api/v1/weather", params={"lat": 53.9, "lon": 25.2})
    forecast = client.get("/api/v1/forecast", params={"lat": 53.9, "lon": 25.2})
    assert current.status_code == 200
    assert forecast.status_code == 200


def test_geocode_proxies_openweathermap(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "owm_api_key", "server-key")
    calls: dict = {}

    def fake_get(url: str, params: dict, timeout: float) -> FakeResponse:
        calls.update(url=url, params=params)
        return FakeResponse(
            [
                {
                    "name": "Лида",
                    "lat": 53.89,
                    "lon": 25.3,
                    "country": "BY",
                    "state": "Гродненская область",
                }
            ]
        )

    monkeypatch.setattr(main.httpx, "get", fake_get)

    response = client.get("/api/v1/geocode", params={"q": "Лида"})
    assert response.status_code == 200
    assert response.json()[0]["name"] == "Лида"
    assert calls["url"] == main.OWM_GEO_URL
    assert calls["params"]["q"] == "Лида"
    assert calls["params"]["appid"] == "server-key"


def test_geocode_rejects_short_query(client: TestClient) -> None:
    assert client.get("/api/v1/geocode", params={"q": "а"}).status_code == 422
