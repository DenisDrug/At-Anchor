"""Приватные настройки клиента.

Пользовательские: тёмная тема и аватар. Технические: адрес backend и токен
доступа (в интерфейс не выводятся, задаются окружением или файлом).
"""

import json
import os
import pathlib
import tempfile

from utils.units import DEFAULT_UNITS, UNIT_OPTIONS

_FILE_NAME = "backend.json"
_CLIENT_FILE_NAME = "client.json"

DEFAULT_NOTIFICATIONS = {
    "fish_activity": True,
    "days_before": 5,
    "time": "17:00",
    "sound": True,
    "vibration": True,
}

# Адрес backend по умолчанию, зашиваемый в сборку. Впишите сюда, например,
# "https://api.example.com" или "http://192.168.1.10:8010".
# Для текущего сервера: "https://148-253-210-198.sslip.io".
# Переопределяется переменной DIARY_API_URL и приватным backend.json.
DEFAULT_BACKEND_URL = "https://148-253-210-198.sslip.io"


def user_data_dir() -> pathlib.Path:
    """Приватный каталог приложения; вне Kivy — ~/.at-anchor."""
    try:
        from kivy.app import App
    except ImportError:
        return pathlib.Path.home() / ".at-anchor"

    app = App.get_running_app()
    if app is None or not getattr(app, "user_data_dir", ""):
        return pathlib.Path.home() / ".at-anchor"
    return pathlib.Path(app.user_data_dir)


def _settings_path() -> pathlib.Path:
    return user_data_dir() / _FILE_NAME


def _read(path: pathlib.Path | None = None) -> dict:
    try:
        data = json.loads((path or _settings_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_private(path: pathlib.Path, payload: dict) -> None:
    """Атомарно пишет JSON с правами 0600."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = json.dumps(payload, ensure_ascii=False)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}-", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            tmp.write(data)
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, path)
    except BaseException:
        pathlib.Path(tmp_name).unlink(missing_ok=True)
        raise


def _client_settings() -> dict:
    return _read(user_data_dir() / _CLIENT_FILE_NAME)


def _save_client_settings(settings: dict) -> None:
    _write_private(user_data_dir() / _CLIENT_FILE_NAME, settings)


def auto_sync_enabled() -> bool:
    """Автосинхронизация после сохранения включена по умолчанию."""
    return bool(_client_settings().get("auto_sync", True))


def save_auto_sync(enabled: bool) -> None:
    settings = _client_settings()
    settings["auto_sync"] = bool(enabled)
    _save_client_settings(settings)


def dark_theme_enabled() -> bool:
    """Тёмная морская тема включена по умолчанию."""
    return bool(_client_settings().get("dark_theme", True))


def save_dark_theme(enabled: bool) -> None:
    settings = _client_settings()
    settings["dark_theme"] = bool(enabled)
    _save_client_settings(settings)


def avatar_path() -> str:
    return str(_client_settings().get("avatar", "") or "")


def save_avatar_path(path: str) -> None:
    settings = _client_settings()
    settings["avatar"] = path
    _save_client_settings(settings)


def units() -> dict:
    """Выбранные единицы измерения с дефолтами из макета."""
    stored = _client_settings().get("units")
    stored = stored if isinstance(stored, dict) else {}
    result = dict(DEFAULT_UNITS)
    for key, options in UNIT_OPTIONS.items():
        value = stored.get(key)
        if value in dict(options):
            result[key] = value
    return result


def save_units(values: dict) -> None:
    current = units()
    for key, options in UNIT_OPTIONS.items():
        value = values.get(key)
        if value in dict(options):
            current[key] = value
    settings = _client_settings()
    settings["units"] = current
    _save_client_settings(settings)


def set_unit(key: str, value: str) -> None:
    if key in UNIT_OPTIONS and value in dict(UNIT_OPTIONS[key]):
        save_units({key: value})


def notifications() -> dict:
    stored = _client_settings().get("notifications")
    stored = stored if isinstance(stored, dict) else {}
    result = dict(DEFAULT_NOTIFICATIONS)
    for key, default in DEFAULT_NOTIFICATIONS.items():
        if key in stored and isinstance(stored[key], type(default)):
            result[key] = stored[key]
    return result


def save_notifications(values: dict) -> None:
    current = notifications()
    for key, default in DEFAULT_NOTIFICATIONS.items():
        if key in values and isinstance(values[key], type(default)):
            current[key] = values[key]
    settings = _client_settings()
    settings["notifications"] = current
    _save_client_settings(settings)


def last_place() -> tuple[float, float] | None:
    """Последнее известное место (lat, lon) из приватного client.json."""
    place = _client_settings().get("place")
    if not isinstance(place, dict):
        return None
    try:
        lat, lon = float(place["lat"]), float(place["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def last_place_source() -> str:
    """«search», если место выбрано поиском; «gps», если определено по GPS."""
    place = _client_settings().get("place")
    if not isinstance(place, dict):
        return ""
    return str(place.get("source", "") or "")


def save_last_place(lat: float, lon: float, name: str = "", source: str = "gps") -> None:
    settings = _client_settings()
    settings["place"] = {
        "lat": float(lat),
        "lon": float(lon),
        "name": str(name).strip(),
        "source": source,
    }
    _save_client_settings(settings)


def last_place_name() -> str:
    """Название ближайшего населённого пункта для последнего места."""
    place = _client_settings().get("place")
    if not isinstance(place, dict):
        return ""
    return str(place.get("name", "") or "")


def save_place_name(lat: float, lon: float, name: str) -> None:
    """Сохраняет название, только если координаты всё ещё последние."""
    settings = _client_settings()
    place = settings.get("place")
    if not isinstance(place, dict) or (
        place.get("lat"),
        place.get("lon"),
    ) != (float(lat), float(lon)):
        return
    place["name"] = str(name).strip()
    _save_client_settings(settings)


def last_reminder() -> str:
    return str(_client_settings().get("last_reminder", "") or "")


def mark_reminder_sent(day: str) -> None:
    settings = _client_settings()
    settings["last_reminder"] = day
    _save_client_settings(settings)


def backend_url() -> str:
    value = (
        os.environ.get("DIARY_API_URL")
        or _read().get("url")
        or DEFAULT_BACKEND_URL
        or ""
    )
    return str(value).strip().rstrip("/")


def backend_token() -> str:
    value = _read().get("token") or os.environ.get("DIARY_API_TOKEN") or ""
    return str(value).strip()


def save_backend(url: str, token: str = "") -> None:
    """Сохраняет адрес и токен; пустой адрес удаляет настройки."""
    path = _settings_path()
    url = url.strip().rstrip("/")
    token = token.strip()

    if not url:
        if path.exists():
            path.unlink()
        return

    _write_private(path, {"url": url, "token": token})


def save_session_token(token: str) -> None:
    path = _settings_path()
    data = _read(path)
    data["token"] = str(token or "").strip()
    if data["token"]:
        _write_private(path, data)
    else:
        data.pop("token", None)
        if data.get("url"):
            _write_private(path, data)
        elif path.exists():
            path.unlink()
