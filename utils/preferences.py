"""Приватные настройки клиента.

Пользовательские: тёмная тема и аватар. Технические: адрес backend и токен
доступа (в интерфейс не выводятся, задаются окружением или файлом).
"""

import json
import os
import pathlib
import tempfile

_FILE_NAME = "backend.json"
_CLIENT_FILE_NAME = "client.json"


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
    """Тёмная тема выключена по умолчанию."""
    return bool(_client_settings().get("dark_theme", False))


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


def backend_url() -> str:
    value = os.environ.get("DIARY_API_URL") or _read().get("url") or ""
    return str(value).strip().rstrip("/")


def backend_token() -> str:
    value = os.environ.get("DIARY_API_TOKEN") or _read().get("token") or ""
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
