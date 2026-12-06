"""Текущее место пользователя для погоды и «Солнце и луна».

Приоритет: место, выбранное поиском; иначе GPS телефона (после запроса
разрешения Android). Если GPS не ответил, берётся последняя известная точка
системы не старше часа, затем последнее сохранённое место. На десктопе GPS
недоступен: берём сохранённое место или резервные координаты.
Шаги пишутся в лог Kivy с префиксом «Location:».
"""

from __future__ import annotations

import threading
import time
from typing import Callable

from kivy.clock import Clock
from kivy.logger import Logger
from kivy.utils import platform

from utils import preferences
from utils.gps import get_gps
from utils.weather_api import current_weather

PERMISSION_TIMEOUT = 60.0
GPS_TIMEOUT = 45.0
LAST_KNOWN_MAX_AGE = 3600.0
POLL_INTERVAL = 0.5
DESKTOP_FALLBACK = (53.9145278, 25.2305)
_LOCATION_PERMISSIONS = ("ACCESS_FINE_LOCATION", "ACCESS_COARSE_LOCATION")

PlaceCallback = Callable[[tuple[float, float] | None, str], None]
NameCallback = Callable[[tuple[float, float], str], None]

_session = 0
_timer = None
_poll = None
_gps = None


def locate(on_done: PlaceCallback) -> None:
    """Место для экранов: выбранное поиском или GPS."""
    if preferences.last_place_source() == "search":
        _shutdown()
        place = preferences.last_place()
        if place is not None:
            on_done(place, "")
            return
    locate_gps(on_done)


def locate_gps(on_done: PlaceCallback) -> None:
    """Определяет место по GPS и вызывает on_done((lat, lon) | None, пояснение).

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
        Logger.exception("Location: permission check failed")
        _fail(f"Нет доступа к геолокации: {exc}", on_done)
        return

    if not missing:
        _start(session, gps, on_done)
        return

    Logger.info(f"Location: requesting permissions {missing}")
    _arm_timer(
        session,
        PERMISSION_TIMEOUT,
        lambda: _timed_out(session, on_done, "Разрешение на геолокацию не получено"),
    )
    try:
        _request_permissions(session, gps, missing, on_done)
    except Exception as exc:
        Logger.exception("Location: permission request failed")
        _fail(f"Не удалось запросить разрешение: {exc}", on_done)
        return
    _schedule_poll(session, gps, on_done)


def _shutdown() -> None:
    global _session, _timer, _poll, _gps
    _session += 1
    if _timer is not None:
        _timer.cancel()
        _timer = None
    _cancel_poll()
    if _gps is not None:
        try:
            _gps.stop()
        except Exception:
            pass
        _gps = None


def _fail(reason: str, on_done: PlaceCallback) -> None:
    _shutdown()
    Logger.info(f"Location: failed: {reason}")
    saved = preferences.last_place()
    if saved is not None:
        on_done(saved, f"{reason}: показано последнее известное место")
    elif platform in ("android", "ios"):
        on_done(None, reason)
    else:
        on_done(DESKTOP_FALLBACK, f"{reason}: показаны резервные координаты")


def _arm_timer(session: int, seconds: float, callback: Callable[[], None]) -> None:
    global _timer
    if session != _session:
        return
    if _timer is not None:
        _timer.cancel()
    _timer = Clock.schedule_once(lambda _dt: callback(), seconds)


def _cancel_poll() -> None:
    global _poll
    if _poll is not None:
        _poll.cancel()
        _poll = None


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


def _schedule_poll(session: int, gps, on_done: PlaceCallback) -> None:
    """Проверяет разрешение опросом: callback p4a может не прийти."""
    global _poll
    if session != _session:
        return
    _cancel_poll()
    _poll = Clock.schedule_interval(
        lambda _dt: _check_permissions(session, gps, on_done), POLL_INTERVAL
    )


def _check_permissions(session: int, gps, on_done: PlaceCallback) -> bool:
    if session != _session:
        return False
    try:
        missing = _missing_permissions()
    except Exception:
        Logger.exception("Location: permission poll failed")
        return True
    if missing:
        return True
    Logger.info("Location: permissions granted (poll)")
    _begin(session, gps, on_done)
    return False


def _permissions_answered(session: int, gps, grants, on_done: PlaceCallback) -> None:
    if session != _session or not grants:
        return
    Logger.info(f"Location: permission answer {grants}")
    if all(grants):
        _begin(session, gps, on_done)
    else:
        _fail("Нет доступа к геолокации: разрешите её в настройках телефона", on_done)


def _begin(session: int, gps, on_done: PlaceCallback) -> None:
    """Запускает GPS один раз, даже если callback и опрос сработали оба."""
    if session != _session or _gps is not None:
        return
    _start(session, gps, on_done)


def _start(session: int, gps, on_done: PlaceCallback) -> None:
    global _gps
    _cancel_poll()
    _gps = gps
    Logger.info("Location: GPS start")
    try:
        gps.configure(
            on_location=lambda **loc: _deliver(_on_fix, session, on_done, loc),
            on_status=lambda stype, _status: _deliver(_on_status, session, on_done, stype),
        )
        gps.start(minTime=1000, minDistance=0)
    except Exception as exc:
        Logger.exception("Location: GPS start failed")
        _fail(f"GPS недоступен: {exc}", on_done)
        return
    _arm_timer(session, GPS_TIMEOUT, lambda: _gps_timed_out(session, on_done))


def _on_fix(session: int, on_done: PlaceCallback, location: dict) -> None:
    if session != _session:
        return
    lat, lon = location.get("lat"), location.get("lon")
    if lat is None or lon is None:
        return
    _shutdown()
    place = (float(lat), float(lon))
    Logger.info(f"Location: fix {place}")
    preferences.save_last_place(*place, source="gps")
    on_done(place, "")


def _on_status(session: int, on_done: PlaceCallback, stype: str) -> None:
    if session == _session and stype == "provider-disabled":
        _fail("Геолокация выключена в настройках телефона", on_done)


def _gps_timed_out(session: int, on_done: PlaceCallback) -> None:
    if session != _session:
        return
    fix = _last_known_fix()
    if fix is not None:
        _shutdown()
        Logger.info(f"Location: using last known fix {fix}")
        preferences.save_last_place(*fix, source="gps")
        on_done(fix, "GPS не ответил: показана последняя известная точка")
        return
    _fail("GPS не нашёл место", on_done)


def _last_known_fix() -> tuple[float, float] | None:
    """Самая свежая точка из системы, если она не старше LAST_KNOWN_MAX_AGE."""
    if platform != "android":
        return None
    try:
        from jnius import autoclass
        from plyer.platforms.android import activity

        context = autoclass("android.content.Context")
        manager = activity.getSystemService(context.LOCATION_SERVICE)
        newest = None
        for provider in manager.getProviders(True).toArray():
            fix = manager.getLastKnownLocation(provider)
            if fix is not None and (newest is None or fix.getTime() > newest.getTime()):
                newest = fix
        if newest is None:
            return None
        age = time.time() - newest.getTime() / 1000.0
        if age > LAST_KNOWN_MAX_AGE:
            return None
        return float(newest.getLatitude()), float(newest.getLongitude())
    except Exception:
        Logger.exception("Location: last known fix failed")
        return None


def _timed_out(session: int, on_done: PlaceCallback, reason: str = "GPS не нашёл место") -> None:
    if session != _session:
        return
    _fail(reason, on_done)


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
