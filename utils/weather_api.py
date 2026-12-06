# utils/weather_api.py
"""
Модуль-обёртка над погодой.

Если задан адрес backend, погода запрашивается через серверный прокси
``/api/v1/weather``: ключ OpenWeatherMap хранится только на сервере и не
попадает в APK. Без backend используется прямой запрос к OWM; тогда ключ
ищется в следующем порядке:

1. переменная окружения OWM_API_KEY;
2. файл, указанный в OWM_KEY_FILE;
3. приватный файл в каталоге приложения (для доставки ключа на устройство);
4. файл ~/.owm_key в домашнем каталоге.

Ключ не должен храниться в репозитории или попадать в сборку APK.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

import requests

from utils import api, preferences

APP_KEY_FILENAME = "owm_key.txt"
HOME_KEY_FILENAME = ".owm_key"
OWM_WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
OWM_FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"
OWM_GEO_URL = "https://api.openweathermap.org/geo/1.0/direct"


def _app_key_path() -> Path | None:
    """Путь к ключу в приватном каталоге Kivy-приложения."""
    try:
        from kivy.app import App
    except ImportError:
        return None

    app = App.get_running_app()
    if app is None:
        return None
    return Path(app.user_data_dir) / APP_KEY_FILENAME


def _home_key_path() -> Path:
    return Path.home() / HOME_KEY_FILENAME


def _key_paths() -> list[Path]:
    """Файлы, в которых может лежать ключ, в порядке приоритета."""
    paths: list[Path] = []

    env_file = os.getenv("OWM_KEY_FILE")
    if env_file:
        paths.append(Path(env_file).expanduser())

    app_path = _app_key_path()
    if app_path is not None:
        paths.append(app_path)

    paths.append(_home_key_path())
    return paths


def _read_key(path: Path) -> str | None:
    try:
        if path.is_file():
            value = path.read_text(encoding="utf-8").strip()
            if value:
                return value
    except (OSError, UnicodeDecodeError):
        pass
    return None


def _load_api_key() -> str | None:
    key = os.getenv("OWM_API_KEY")
    if key and key.strip():
        return key.strip()

    for path in _key_paths():
        value = _read_key(path)
        if value:
            return value

    return None


def api_key_source() -> str | None:
    """Где найден ключ. None, если ключа нет."""
    if os.getenv("OWM_API_KEY", "").strip():
        return "переменная окружения OWM_API_KEY"

    env_file = os.getenv("OWM_KEY_FILE")
    if env_file:
        path = Path(env_file).expanduser()
        if _read_key(path):
            return f"файл {path}"

    app_path = _app_key_path()
    if app_path is not None and _read_key(app_path):
        return "приватный файл приложения"

    home_path = _home_key_path()
    if _read_key(home_path):
        return f"файл {home_path}"

    return None


def weather_configured() -> bool:
    """Погода доступна через backend или через локальный ключ."""
    return bool(preferences.backend_url()) or _load_api_key() is not None


def has_api_key() -> bool:
    """Совместимый псевдоним: настроен ли источник погоды."""
    return weather_configured()


def save_api_key(key: str) -> Path:
    """Сохранить ключ в приватном каталоге приложения (или ~/.owm_key)."""
    value = key.strip()
    if not value:
        raise ValueError("Ключ OpenWeatherMap не может быть пустым")
    if any(ch.isspace() for ch in value):
        raise ValueError("Ключ OpenWeatherMap не должен содержать пробелов")

    path = _app_key_path() or _home_key_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        # На некоторых платформах chmod недоступен — это не критично.
        pass
    return path


def clear_api_key() -> bool:
    """Удалить ключ из приватного файла приложения. Окружение не трогаем."""
    path = _app_key_path()
    if path is None:
        return False
    try:
        if not path.is_file():
            return False
        path.unlink()
        return True
    except OSError:
        return False


def _require_key(api_key: str | None = None) -> str:
    key = api_key or _load_api_key()
    if not key:
        raise RuntimeError(
            "Ключ OpenWeatherMap не задан. Укажите его в переменной окружения "
            "OWM_API_KEY, в OWM_KEY_FILE или в ~/.owm_key."
        )
    return key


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
    :param api_key: можно передать ключ явно; иначе берётся из окружения/файла
    :param timeout: таймаут запроса в секундах
    :raises RuntimeError: если ключ не задан и backend не подключён
    :raises requests.RequestException: проблемы сети/HTTP-статус≠200
    :raises utils.api.ApiError: ошибка серверного прокси
    """
    if api_key is None and preferences.backend_url():
        return api.weather(lat, lon, lang=lang, units=units)

    key = _require_key(api_key)

    response = requests.get(
        OWM_WEATHER_URL,
        params={
            "lat": lat,
            "lon": lon,
            "appid": key,
            "units": units,
            "lang": lang,
        },
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()  # type: ignore[no-any-return]


def forecast(
    lat: float,
    lon: float,
    lang: str = "ru",
    units: str = "metric",
    cnt: int = 40,
    api_key: str | None = None,
    timeout: int = 5,
) -> Dict[str, Any]:
    """Прогноз на 5 дней; ключ остаётся на сервере при подключённом backend."""
    if api_key is None and preferences.backend_url():
        return api.forecast(lat, lon, lang=lang, units=units, cnt=cnt)

    key = _require_key(api_key)
    response = requests.get(
        OWM_FORECAST_URL,
        params={
            "lat": lat,
            "lon": lon,
            "appid": key,
            "units": units,
            "lang": lang,
            "cnt": cnt,
        },
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()  # type: ignore[no-any-return]


def weather_by_city_id(
    city_id: int,
    lang: str = "ru",
    units: str = "metric",
    api_key: str | None = None,
    timeout: int = 5,
) -> Dict[str, Any]:
    """Запрос погоды по ID города (fallback, когда нет GPS)."""
    key = _require_key(api_key)

    response = requests.get(
        OWM_WEATHER_URL,
        params={
            "id": city_id,
            "appid": key,
            "units": units,
            "lang": lang,
        },
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()  # type: ignore[no-any-return]


# ----------------------------------------------------------------------
# Поиск населённого пункта
# ----------------------------------------------------------------------
def geocode(
    query: str,
    limit: int = 5,
    api_key: str | None = None,
    timeout: int = 5,
) -> list:
    """Сырой ответ геокодинга OpenWeatherMap (через backend, если он задан)."""
    if api_key is None and preferences.backend_url():
        return api.geocode(query, limit=limit)

    key = _require_key(api_key)
    response = requests.get(
        OWM_GEO_URL,
        params={"q": query, "limit": limit, "appid": key},
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()  # type: ignore[no-any-return]


def place_options(items) -> list[dict]:
    """Короткие варианты для выбора: название, координаты и регион."""
    options: list[dict] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            lat, lon = float(item["lat"]), float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        local = item.get("local_names") if isinstance(item.get("local_names"), dict) else {}
        name = str(local.get("ru") or item.get("name") or "").strip()
        if not name:
            continue
        region = ", ".join(
            part
            for part in (
                str(item.get("state") or "").strip(),
                str(item.get("country") or "").strip(),
            )
            if part
        )
        options.append({"name": name, "lat": lat, "lon": lon, "region": region})
    return options
