# utils/weather_api.py
"""
Модуль-обёртка над REST-API OpenWeatherMap.
Считывает ключ из переменной окружения OWM_API_KEY или из
файла .owm_key в домашней директории пользователя.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

import requests

# ----------------------------------------------------------------------
# Где берём ключ
# ----------------------------------------------------------------------
def _load_api_key() -> str | None:
    """
    Порядок поиска ключа OpenWeatherMap:

    1. Переменная окружения  OWM_API_KEY
    2. Файл  data/owm_key.txt  (поставляется вместе с приложением)
    3. Файл  ~/.owm_key        в домашнем каталоге пользователя
    """
    # 1) переменная окружения
    key = os.getenv("OWM_API_KEY")
    if key:
        return key.strip()

    # 2) локальный файл в ресурсах проекта
    local_key_path = Path(__file__).resolve().parent.parent / "data" / "owm_key.txt"
    if local_key_path.exists():
        return local_key_path.read_text(encoding="utf-8").strip()

    # 3) файл в HOME
    home_key_path = Path.home() / ".owm_key"
    if home_key_path.exists():
        return home_key_path.read_text(encoding="utf-8").strip()

    # ключ не найден
    return None


_API_KEY: str | None = _load_api_key()


# ----------------------------------------------------------------------
# Запрос текущей погоды
# ----------------------------------------------------------------------
def current_weather(
    lat: float,
    lon: float,
    lang: str = "ru",
    units: str = "metric",
    api_key: str | None = None,
    timeout: int = 5,
) -> Dict[str, Any]:
    """
    Возвращает словарь JSON, полученный от OpenWeatherMap.
    :param lat: широта
    :param lon: долгота
    :param lang: язык ответа (ru, en, …)
    :param units: 'metric', 'imperial' или 'standard'
    :param api_key: можно передать ключ явно; иначе берётся глобальный
    :param timeout: таймаут запроса в секундах
    :raises RuntimeError: если ключ не задан
    :raises requests.RequestException: проблемы сети/HTTP-статус≠200
    """
    key = api_key or _API_KEY
    if not key:
        raise RuntimeError(
            "Ключ OpenWeatherMap не задан! "
            "Добавьте переменную окружения OWM_API_KEY "
            "или файл ~/.owm_key с ключом."
        )

    url = (
        "https://api.openweathermap.org/data/2.5/weather?"
        f"lat={lat}&lon={lon}&appid={key}&units={units}&lang={lang}"
    )

    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.json()  # type: ignore[no-any-return]


def weather_by_city_id(
    city_id: int,
    lang: str = "ru",
    units: str = "metric",
    api_key: str | None = None,
    timeout: int = 5,
) -> Dict[str, Any]:
    """
    Запрос погоды по ID города (fallback, когда нет GPS).
    """
    key = api_key or _API_KEY
    if not key:
        raise RuntimeError("OWM_API_KEY не задан")

    url = (
        "https://api.openweathermap.org/data/2.5/weather?"
        f"id={city_id}&appid={key}&units={units}&lang={lang}"
    )
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    return resp.json()