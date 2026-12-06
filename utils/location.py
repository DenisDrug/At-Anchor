"""Текущее место пользователя для погоды и «Солнце и луна».

На телефоне место берётся из GPS после запроса разрешения Android. Если GPS
не дал точку за GPS_TIMEOUT секунд или выключен, используется последнее
сохранённое место. На десктопе GPS недоступен: берём сохранённое место или
резервные координаты.
"""

from __future__ import annotations

import threading
from typing import Callable

from kivy.clock import Clock
from kivy.utils import platform

from utils import preferences
from utils.gps import get_gps
from utils.weather_api import current_weather

GPS_TIMEOUT = 20.0
DESKTOP_FALLBACK = (53.9145278, 25.2305)
_LOCATION_PERMISSIONS = ("ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION")

PlaceCallback = Callable[[tuple[float, float] | None, str], None]
NameCallback = Callable[[tuple[float, float], str], None]

_session = 0
_timer = None
_gps = None


def locate(on_done: PlaceCallback) -> None:
    """Определяет место и вызывает on_done((lat, lon) | None, пояснение).

    Пояснение пустое, если место получено с GPS только что.
    """
    _shutdown()
    gps = get_gps()
    if gps is None:
        _fail("GPS доступен только на телефоне", on_done)
        return

    session = _session
    try:
        missing = _missing_permissions()
    except Exception as exc:
        _fail(f"Нет доступа к геолокации: {exc}", on_done)
        return

    if missing:
        _request_permissions(session, gps, missing, on_done)
    else:
        _start(session, gps, on_done)


def _shutdown() -> None:
    global _session, _timer, _gps
    _session += 1
    if _timer is not None:
        _timer.cancel()
        _timer = None
    if _gps is not None:
        try:
            _gps.stop()
        except Exception:
            pass
        _gps = None


def _fail(reason: str, on_done: PlaceCallback) -> None:
    saved = preferences.last_place()
    if saved is not None:
        on_done(saved, f"{reason}: показано последнее известное место")
    elif platform in ("android", "ios"):
        on_done(None, reason)
    else:
        on_done(DESKTOP_FALLBACK, f"{reason}: показаны резервные координаты")


def _missing_permissions() -> list[str]:
    if platform != "android":
        return []
    from android.permissions import Permission, check_permission

    return [
        name
        for name in _LOCATION_PERMISSIONS
        if not check_permission(getattr(Permission, name))
    ]


def _request_permissions(session: int, gps, missing: list[str], on_done: PlaceCallback) -> None:
    from android.permissions import Permission, request_permissions

    names = [getattr(Permission, name) for name in missing]

    def answered(_permissions, grants):
        _deliver(_permissions_answered, session, gps, grants, on_done)

    request_permissions(names, answered)


def _permissions_answered(session: int, gps, grants, on_done: PlaceCallback) -> None:
    if session != _session:
        return
    if all(grants):
        _start(session, gps, on_done)
    else:
        _fail("Нет доступа к геолокации: разрешите её в настройках телефона", on_done)


def _start(session: int, gps, on_done: PlaceCallback) -> None:
    global _gps, _timer
    try:
        gps.configure(
            on_location=lambda **loc: _deliver(_on_fix, session, on_done, loc),
            on_status=lambda stype, _status: _deliver(_on_status, session, on_done, stype),
        )
        _gps = gps
        gps.start(minTime=1000, minDistance=0)
    except Exception as exc:
        _fail(f"GPS недоступен: {exc}", on_done)
        return
    _timer = Clock.schedule_once(lambda _dt: _timed_out(session, on_done), GPS_TIMEOUT)


def _on_fix(session: int, on_done: PlaceCallback, location: dict) -> None:
    if session != _session:
        return
    lat, lon = location.get("lat"), location.get("lon")
    if lat is None or lon is None:
        return
    _shutdown()
    place = (float(lat), float(lon))
    preferences.save_last_place(*place)
    on_done(place, "")


def _on_status(session: int, on_done: PlaceCallback, stype: str) -> None:
    if session == _session and stype == "provider-disabled":
        _shutdown()
        _fail("Геолокация выключена в настройках телефона", on_done)


def _timed_out(session: int, on_done: PlaceCallback) -> None:
    if session != _session:
        return
    _shutdown()
    _fail("GPS не определил место", on_done)


def resolve_name(place: tuple[float, float], on_done: NameCallback) -> None:
    """Узнаёт название ближайшего населённого пункта в фоновом потоке.

    on_done(place, name) вызывается в главном потоке; name пустой, если сети нет.
    """

    def work() -> None:
        _deliver(on_done, place, _lookup_name(place))

    threading.Thread(target=work, daemon=True).start()


def _lookup_name(place: tuple[float, float]) -> str:
    try:
        data = current_weather(place[0], place[1])
    except Exception:
        return ""
    name = str(data.get("name") or "").strip()
    if name:
        preferences.save_place_name(place[0], place[1], name)
    return name


def _deliver(func, *args) -> None:
    """Переносит вызов из потока GPS/разрешений в главный поток Kivy."""
    Clock.schedule_once(lambda _dt: func(*args), 0)
