"""Локальные аккаунты и гостевая сессия.

Аккаунты хранятся только на устройстве: приложение остаётся офлайн-дневником,
а вход нужен для доступа к уловам и будущей синхронизации. Пароли не хранятся
в открытом виде — только соль и PBKDF2-хеш.
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
import time
from pathlib import Path

from utils.preferences import user_data_dir

_FILE_NAME = "accounts.json"
_ITERATIONS = 200_000
_RESET_TTL = 60 * 60  # час на переход по ссылке

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(ValueError):
    """Понятная пользователю ошибка входа или регистрации."""


def _path() -> Path:
    return user_data_dir() / _FILE_NAME


def _read() -> dict:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    if not isinstance(data.get("accounts"), dict):
        data["accounts"] = {}
    return data


def _write(payload: dict) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}-", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            json.dump(payload, tmp, ensure_ascii=False)
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def normalize_email(email: str) -> str:
    return str(email or "").strip().lower()


def validate_email(email: str) -> str:
    value = normalize_email(email)
    if not value:
        raise AuthError("Введите email")
    if len(value) > 254 or not _EMAIL_RE.match(value):
        raise AuthError("Проверьте формат email")
    return value


def validate_password(password: str) -> str:
    value = str(password or "")
    if len(value) < 8:
        raise AuthError("Пароль должен быть не короче 8 символов")
    if len(value) > 128:
        raise AuthError("Пароль слишком длинный")
    return value


def _hash_password(password: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        _ITERATIONS,
    )
    return digest.hex()


def _public(account: dict) -> dict:
    return {
        "name": str(account.get("name") or ""),
        "email": str(account.get("email") or ""),
        "created_at": str(account.get("created_at") or ""),
    }


def current_user() -> dict | None:
    """Возвращает активного пользователя или None для гостя."""
    data = _read()
    email = normalize_email(data.get("session") or "")
    account = data["accounts"].get(email)
    return _public(account) if isinstance(account, dict) else None


def is_guest() -> bool:
    return current_user() is None


def register(name: str, email: str, password: str, confirm: str) -> dict:
    """Создаёт локальный аккаунт и сразу открывает сессию."""
    name = str(name or "").strip()
    if not name:
        raise AuthError("Введите имя")
    if len(name) > 80:
        raise AuthError("Имя слишком длинное")
    email = validate_email(email)
    password = validate_password(password)
    if password != str(confirm or ""):
        raise AuthError("Пароли не совпадают")

    data = _read()
    if email in data["accounts"]:
        raise AuthError("Аккаунт с таким email уже существует")

    salt = secrets.token_hex(16)
    account = {
        "name": name,
        "email": email,
        "salt": salt,
        "hash": _hash_password(password, salt),
        "created_at": str(int(time.time())),
    }
    data["accounts"][email] = account
    data["session"] = email
    data.pop("reset", None)
    _write(data)
    return _public(account)


def login(email: str, password: str) -> dict:
    """Проверяет пароль и сохраняет сессию."""
    email = normalize_email(email)
    if not email or not password:
        raise AuthError("Введите email и пароль")

    data = _read()
    account = data["accounts"].get(email)
    if not isinstance(account, dict):
        raise AuthError("Неверный email или пароль")

    salt = str(account.get("salt") or "")
    expected = str(account.get("hash") or "")
    try:
        actual = _hash_password(str(password), salt)
    except ValueError as exc:
        raise AuthError("Неверный email или пароль") from exc
    if not hmac.compare_digest(actual, expected):
        raise AuthError("Неверный email или пароль")

    data["session"] = email
    _write(data)
    return _public(account)


def logout() -> None:
    data = _read()
    data.pop("session", None)
    _write(data)


def request_reset(email: str) -> str | None:
    """Создаёт локальный токен сброса; неизвестный email не раскрывает себя."""
    email = validate_email(email)
    data = _read()
    account = data["accounts"].get(email)
    if not isinstance(account, dict):
        return None

    token = secrets.token_urlsafe(24)
    data["reset"] = {
        "email": email,
        "token": token,
        "expires": int(time.time()) + _RESET_TTL,
    }
    _write(data)
    return token


def reset_password(email: str, token: str, password: str, confirm: str) -> dict:
    """Завершает локальный сброс пароля и открывает сессию."""
    email = validate_email(email)
    password = validate_password(password)
    if password != str(confirm or ""):
        raise AuthError("Пароли не совпадают")

    data = _read()
    reset = data.get("reset")
    if not isinstance(reset, dict):
        raise AuthError("Ссылка недействительна или истекла")
    if (
        normalize_email(reset.get("email") or "") != email
        or not hmac.compare_digest(str(reset.get("token") or ""), str(token or ""))
        or int(reset.get("expires") or 0) < int(time.time())
    ):
        raise AuthError("Ссылка недействительна или истекла")

    account = data["accounts"].get(email)
    if not isinstance(account, dict):
        raise AuthError("Аккаунт не найден")

    salt = secrets.token_hex(16)
    account["salt"] = salt
    account["hash"] = _hash_password(password, salt)
    data["session"] = email
    data.pop("reset", None)
    _write(data)
    return _public(account)
