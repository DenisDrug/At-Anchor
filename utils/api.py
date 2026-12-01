"""HTTP-клиент backend'а At Anchor."""

import requests

from utils.preferences import backend_token, backend_url

TIMEOUT = 15.0


class ApiError(RuntimeError):
    """Понятная для UI ошибка обращения к серверу."""


def _headers() -> dict[str, str]:
    token = backend_token()
    return {"Authorization": f"Bearer {token}"} if token else {}


def _request(method: str, path: str, payload: dict | None = None) -> dict:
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
        raise ApiError(f"Сервер вернул ошибку HTTP {response.status_code}")

    try:
        data = response.json()
    except ValueError as exc:
        raise ApiError("Сервер вернул некорректный ответ") from exc
    if not isinstance(data, dict):
        raise ApiError("Сервер вернул некорректный ответ")
    return data


def sync_notes(notes: list[dict]) -> dict:
    """Отправляет локальные заметки и получает все заметки сервера."""
    return _request("POST", "/api/v1/notes/sync", {"notes": notes})
