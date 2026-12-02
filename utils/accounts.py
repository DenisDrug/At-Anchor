"""Server backed account operations; only the bearer session token is persisted."""

import re

from utils import api
from utils.preferences import backend_token, backend_url, save_session_token


class AuthError(ValueError):
    """Readable account or connection error for the auth screens."""


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_user: dict | None = None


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


def _call(operation, *args):
    try:
        if not backend_url():
            raise AuthError("Сначала задайте адрес сервера в настройках")
        return operation(*args)
    except api.ApiError as exc:
        raise AuthError(str(exc)) from exc


def _accept(result: dict) -> dict:
    global _user
    save_session_token(result["token"])
    _user = {"name": result["name"], "email": result["email"]}
    return _user


def current_user() -> dict | None:
    global _user
    if not backend_token() or not backend_url():
        _user = None
        return None
    try:
        _user = _call(api.me)
    except AuthError:
        _user = None
        save_session_token("")
    return _user


def is_guest() -> bool:
    return current_user() is None


def register(name: str, email: str, password: str, confirm: str) -> dict:
    name = str(name or "").strip()
    if not name:
        raise AuthError("Введите имя")
    if len(name) > 80:
        raise AuthError("Имя слишком длинное")
    email = validate_email(email)
    password = validate_password(password)
    if password != str(confirm or ""):
        raise AuthError("Пароли не совпадают")
    return _accept(_call(api.register, name, email, password))


def login(email: str, password: str) -> dict:
    email = validate_email(email)
    if not password:
        raise AuthError("Введите email и пароль")
    return _accept(_call(api.login, email, str(password)))


def logout() -> None:
    global _user
    try:
        if backend_token() and backend_url():
            try:
                _call(api.logout)
            except AuthError:
                pass  # The device can still log out while offline.
    finally:
        save_session_token("")
        _user = None


def request_reset(email: str) -> None:
    validate_email(email)
    raise AuthError("Сброс пароля недоступен: серверу требуется настроенная доставка писем")


def reset_password(email: str, token: str, password: str, confirm: str) -> dict:
    raise AuthError("Сброс пароля недоступен: серверу требуется настроенная доставка писем")
