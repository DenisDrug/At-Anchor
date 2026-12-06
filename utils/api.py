"""HTTP-клиент backend'а At Anchor."""

from typing import Any
from urllib.parse import urlencode

import requests

from utils.preferences import backend_token, backend_url

TIMEOUT = 15.0


class ApiError(RuntimeError):
    """Понятная для UI ошибка обращения к серверу."""


def _headers() -> dict[str, str]:
    token = backend_token()
    return {"Authorization": f"Bearer {token}"} if token else {}


def _request(method: str, path: str, payload: dict | None = None) -> Any:
    base = backend_url()
    if not base:
        raise ApiError("Адрес сервера не задан")

    try:
        response = requests.request(
            method,
            f"{base}{path}",
            json=payload,
            headers=_headers(),
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise ApiError(f"Сервер недоступен: {exc}") from exc

    if response.status_code == 401:
        raise ApiError("Сервер отклонил токен доступа")
    if response.status_code >= 400:
        detail = None
        try:
            body = response.json()
        except ValueError:
            body = None
        if isinstance(body, dict) and body.get("detail"):
            detail = str(body["detail"])
        raise ApiError(detail or f"Сервер вернул ошибку HTTP {response.status_code}")

    if response.status_code == 204:
        return {}
    try:
        data = response.json()
    except ValueError as exc:
        raise ApiError("Сервер вернул некорректный ответ") from exc
    if not isinstance(data, dict | list):
        raise ApiError("Сервер вернул некорректный ответ")
    return data


def sync_notes(notes: list[dict]) -> dict:
    """Отправляет локальные заметки и получает все заметки сервера."""
    return _request("POST", "/api/v1/notes/sync", {"notes": notes})


def register(name: str, email: str, password: str) -> dict:
    return _request("POST", "/api/v1/auth/register", {"name": name, "email": email, "password": password})


def login(email: str, password: str) -> dict:
    return _request("POST", "/api/v1/auth/login", {"email": email, "password": password})


def logout() -> None:
    _request("POST", "/api/v1/auth/logout")


def me() -> dict:
    return _request("GET", "/api/v1/auth/me")


def weather(
    lat: float,
    lon: float,
    lang: str = "ru",
    units: str = "metric",
) -> dict:
    """Текущая погода через backend; ключ OWM остаётся на сервере."""
    query = urlencode({"lat": lat, "lon": lon, "lang": lang, "units": units})
    return _request("GET", f"/api/v1/weather?{query}")


def forecast(
    lat: float,
    lon: float,
    lang: str = "ru",
    units: str = "metric",
    cnt: int = 40,
) -> dict:
    """Прогноз на 5 дней через backend."""
    query = urlencode(
        {"lat": lat, "lon": lon, "lang": lang, "units": units, "cnt": cnt}
    )
    return _request("GET", f"/api/v1/forecast?{query}")


def geocode(query: str, limit: int = 5) -> list:
    """Поиск населённых пунктов через backend; ключ OWM остаётся на сервере."""
    params = urlencode({"q": query, "limit": limit})
    return _request("GET", f"/api/v1/geocode?{params}")
