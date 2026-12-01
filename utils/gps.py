"""GPS через Plyer только на мобильных платформах.

На десктопе у Plyer нет GPS-бэкенда, и обращение к прокси печатает
ModuleNotFoundError. Поэтому импортируем и используем GPS только там,
где он реально есть.
"""

from kivy.utils import platform


def get_gps():
    if platform not in ("android", "ios"):
        return None
    try:
        from plyer import gps
    except Exception:
        return None
    return gps
