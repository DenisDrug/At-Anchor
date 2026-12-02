"""Солнце и луна без внешних зависимостей.

Солнечные события считаются по формулам NOAA, положение Луны — по
упрощённым формулам Пола Шлайтера (точность около нескольких минут для
восходов/заходов). Этого достаточно для рыбацкого календаря и анимации.
"""

import math
from datetime import date, datetime, time, timedelta, timezone

_RAD = math.pi / 180.0
_DEG = 180.0 / math.pi
_SYNODIC_MONTH = 29.530588853


def _tz(tz=None):
    return tz or datetime.now().astimezone().tzinfo or timezone.utc


def _julian(dt: datetime) -> float:
    """Юлианская дата для aware-datetime (UTC)."""
    dt = dt.astimezone(timezone.utc)
    year, month = dt.year, dt.month
    day = (
        dt.day
        + dt.hour / 24.0
        + dt.minute / 1440.0
        + dt.second / 86400.0
        + dt.microsecond / 86400_000_000.0
    )
    if month <= 2:
        year -= 1
        month += 12
    a = year // 100
    b = 2 - a + a // 4
    return (
        int(365.25 * (year + 4716))
        + int(30.6001 * (month + 1))
        + day
        + b
        - 1524.5
    )


def _local_midnight(day: date, tz) -> datetime:
    return datetime.combine(day, time.min, tzinfo=tz)


def _from_utc_minutes(day: date, minutes: float, tz) -> datetime:
    """Минуты от полуночи UTC; результат приводится к нужной локальной дате."""
    midnight = datetime.combine(day, time.min, tzinfo=timezone.utc)
    result = (midnight + timedelta(minutes=minutes)).astimezone(tz)
    if result.date() < day:
        result += timedelta(days=1)
    elif result.date() > day:
        result -= timedelta(days=1)
    return result


def _sun_position(jd: float) -> tuple[float, float, float]:
    """Склонение, уравнение времени (мин) и эклиптическая долгота."""
    t = (jd - 2451545.0) / 36525.0
    l0 = 280.46646 + 36000.76983 * t + 0.0003032 * t * t
    m = 357.52911 + 35999.05029 * t - 0.0001537 * t * t
    e = 0.016708634 - 0.000042037 * t - 0.0000001267 * t * t
    c = (
        (1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(m * _RAD)
        + (0.019993 - 0.000101 * t) * math.sin(2 * m * _RAD)
        + 0.000289 * math.sin(3 * m * _RAD)
    )
    true_long = l0 + c
    omega = 125.04 - 1934.136 * t
    lam = true_long - 0.00569 - 0.00478 * math.sin(omega * _RAD)
    epsilon = 23.439291 - 0.0130042 * t
    decl = math.asin(
        math.sin(epsilon * _RAD) * math.sin(lam * _RAD)
    ) * _DEG
    y = math.tan(epsilon * _RAD / 2.0) ** 2
    eqtime = 4.0 * _DEG * (
        y * math.sin(2 * l0 * _RAD)
        - 2 * e * math.sin(m * _RAD)
        + 4 * e * y * math.sin(m * _RAD) * math.cos(2 * l0 * _RAD)
        - 0.5 * y * y * math.sin(4 * l0 * _RAD)
        - 1.25 * e * e * math.sin(2 * m * _RAD)
    )
    return decl, eqtime, lam % 360.0


def _hour_angle(lat: float, decl: float, zenith: float) -> float | None:
    cos_h = (
        math.cos(zenith * _RAD)
        - math.sin(lat * _RAD) * math.sin(decl * _RAD)
    ) / (math.cos(lat * _RAD) * math.cos(decl * _RAD))
    if cos_h > 1.0 or cos_h < -1.0:
        return None
    return math.acos(cos_h) * _DEG


def solar_times(lat: float, lon: float, day: date, tz=None) -> dict:
    """Восход, закат, рассвет, сумерки, полдень и полночь (локальное время)."""
    tz = _tz(tz)
    jd = _julian(datetime.combine(day, time(12), tzinfo=tz))
    decl, eqtime, _ = _sun_position(jd)

    def event(zenith: float, sunrise: bool) -> datetime | None:
        ha = _hour_angle(lat, decl, zenith)
        if ha is None:
            return None
        minutes = 720.0 - 4.0 * (lon + (ha if sunrise else -ha)) - eqtime
        return _from_utc_minutes(day, minutes, tz)

    sunrise = event(90.833, True)
    sunset = event(90.833, False)
    dawn = event(96.0, True)
    dusk = event(96.0, False)
    noon = _from_utc_minutes(day, 720.0 - 4.0 * lon - eqtime, tz)
    midnight = _from_utc_minutes(day, 720.0 - 4.0 * lon - eqtime + 720.0, tz)

    day_length = None
    if sunrise and sunset:
        day_length = (sunset - sunrise).total_seconds()
    return {
        "sunrise": sunrise,
        "sunset": sunset,
        "dawn": dawn,
        "dusk": dusk,
        "noon": noon,
        "midnight": midnight,
        "day_seconds": day_length,
        "night_seconds": 86400.0 - day_length if day_length is not None else None,
        "polar": day_length is None,
    }


def _moon_ecliptic(jd: float) -> tuple[float, float, float]:
    """Эклиптическая долгота/широта (градусы) и расстояние (км)."""
    d = jd - 2451543.5
    n = 125.1228 - 0.0529538083 * d
    inc = 5.1454
    w = 318.0634 + 0.1643573223 * d
    a = 60.2666
    e = 0.054900
    m = 115.3654 + 13.0649929509 * d

    e_anom = m + e * _DEG * math.sin(m * _RAD) * (
        1.0 + e * math.cos(m * _RAD)
    )
    xv = a * (math.cos(e_anom * _RAD) - e)
    yv = a * math.sqrt(1.0 - e * e) * math.sin(e_anom * _RAD)
    v = math.atan2(yv, xv) * _DEG
    r = math.hypot(xv, yv)

    xh = r * (
        math.cos(n * _RAD) * math.cos((v + w) * _RAD)
        - math.sin(n * _RAD) * math.sin((v + w) * _RAD) * math.cos(inc * _RAD)
    )
    yh = r * (
        math.sin(n * _RAD) * math.cos((v + w) * _RAD)
        + math.cos(n * _RAD) * math.sin((v + w) * _RAD) * math.cos(inc * _RAD)
    )
    zh = r * math.sin((v + w) * _RAD) * math.sin(inc * _RAD)
    lon = math.atan2(yh, xh) * _DEG
    lat = math.atan2(zh, math.hypot(xh, yh)) * _DEG

    ls = 282.9404 + 4.70935e-5 * d
    ms = 356.0470 + 0.9856002585 * d
    lm = n + w + m
    dm = lm - ls
    f = lm - n

    lon += (
        -1.274 * math.sin((m - 2 * dm) * _RAD)
        + 0.658 * math.sin(2 * dm * _RAD)
        - 0.186 * math.sin(ms * _RAD)
        - 0.059 * math.sin((2 * m - 2 * dm) * _RAD)
        - 0.057 * math.sin((m - 2 * dm + ms) * _RAD)
        + 0.053 * math.sin((m + 2 * dm) * _RAD)
        + 0.046 * math.sin((2 * dm - ms) * _RAD)
        + 0.041 * math.sin((m - ms) * _RAD)
        - 0.035 * math.sin(dm * _RAD)
        - 0.031 * math.sin((m + ms) * _RAD)
        - 0.015 * math.sin((2 * f - 2 * dm) * _RAD)
        + 0.011 * math.sin((m - 4 * dm) * _RAD)
    )
    lat += (
        -0.173 * math.sin((f - 2 * dm) * _RAD)
        - 0.055 * math.sin((m - f - 2 * dm) * _RAD)
        - 0.046 * math.sin((m + f - 2 * dm) * _RAD)
        + 0.033 * math.sin((f + 2 * dm) * _RAD)
        + 0.017 * math.sin((2 * m + f) * _RAD)
    )
    r += -0.58 * math.cos((m - 2 * dm) * _RAD) - 0.46 * math.cos(
        2 * dm * _RAD
    )
    return lon % 360.0, lat, r * 6371.0


def _moon_altitude(jd: float, lat: float, lon: float) -> float:
    """Высота Луны над горизонтом в градусах."""
    moon_lon, moon_lat, _ = _moon_ecliptic(jd)
    obliquity = 23.4393 - 3.563e-7 * (jd - 2451543.5)
    xe = math.cos(moon_lat * _RAD) * math.cos(moon_lon * _RAD)
    ye = math.cos(moon_lat * _RAD) * math.sin(moon_lon * _RAD)
    ze = math.sin(moon_lat * _RAD)
    yq = ye * math.cos(obliquity * _RAD) - ze * math.sin(obliquity * _RAD)
    zq = ye * math.sin(obliquity * _RAD) + ze * math.cos(obliquity * _RAD)
    ra = math.atan2(yq, xe) * _DEG
    dec = math.atan2(zq, math.hypot(xe, yq)) * _DEG

    t = (jd - 2451545.0) / 36525.0
    gmst = (
        280.46061837
        + 360.98564736629 * (jd - 2451545.0)
        + 0.000387933 * t * t
        - t * t * t / 38710000.0
    )
    ha = (gmst + lon - ra) % 360.0
    if ha > 180.0:
        ha -= 360.0
    return math.asin(
        math.sin(lat * _RAD) * math.sin(dec * _RAD)
        + math.cos(lat * _RAD)
        * math.cos(dec * _RAD)
        * math.cos(ha * _RAD)
    ) * _DEG


def _moon_events(lat: float, lon: float, day: date, tz) -> tuple:
    """Ищет пересечения высоты Луны с горизонтом за локальные сутки."""
    start = _local_midnight(day, tz).astimezone(timezone.utc)
    step = timedelta(minutes=10)
    previous = None
    rise = None
    set_ = None
    transit = None
    transit_alt = -90.0
    current = start
    for _ in range(145):
        altitude = _moon_altitude(_julian(current), lat, lon)
        if altitude > transit_alt:
            transit_alt = altitude
            transit = current
        if previous is not None:
            prev_alt, prev_time = previous
            if prev_alt <= 0.0 < altitude and rise is None:
                rise = _interpolate(prev_time, current, prev_alt, altitude)
            elif prev_alt >= 0.0 > altitude and set_ is None:
                set_ = _interpolate(prev_time, current, prev_alt, altitude)
        previous = (altitude, current)
        current += step
    return (
        rise.astimezone(tz) if rise else None,
        set_.astimezone(tz) if set_ else None,
        transit.astimezone(tz) if transit else None,
    )


def _interpolate(
    start: datetime, end: datetime, start_value: float, end_value: float
) -> datetime:
    span = end_value - start_value
    ratio = 0.0 if not span else -start_value / span
    ratio = max(0.0, min(1.0, ratio))
    return start + (end - start) * ratio


def moon_info(lat: float, lon: float, day: date, now=None, tz=None) -> dict:
    """Фаза, расстояние, восход/заход и прогресс анимации для Луны."""
    tz = _tz(tz)
    now = now or datetime.now(tz)
    if now.tzinfo is None:
        now = now.replace(tzinfo=tz)
    else:
        now = now.astimezone(tz)
    if now.date() != day:
        now = datetime.combine(day, now.timetz().replace(tzinfo=None), tzinfo=tz)

    jd = _julian(now)
    moon_lon, _, distance = _moon_ecliptic(jd)
    _, _, sun_lon = _sun_position(jd)
    elongation = (moon_lon - sun_lon) % 360.0
    illumination = (1.0 - math.cos(elongation * _RAD)) / 2.0
    age = elongation / 360.0 * _SYNODIC_MONTH
    rise, set_, transit = _moon_events(lat, lon, day, tz)

    progress = 0.5
    if rise and set_ and set_ > rise:
        progress = (now - rise).total_seconds() / (set_ - rise).total_seconds()
    elif rise and not set_:
        progress = 0.0
    elif set_ and not rise:
        progress = 1.0
    progress = max(0.0, min(1.0, progress))

    return {
        "rise": rise,
        "set": set_,
        "transit": transit,
        "distance_km": distance,
        "illumination": illumination,
        "age_days": age,
        "phase": _phase_name(age),
        "progress": progress,
    }


def _phase_name(age: float) -> str:
    if age < 1.85:
        return "новолуние"
    if age < 5.54:
        return "молодая луна"
    if age < 9.23:
        return "первая четверть"
    if age < 12.91:
        return "растущая луна"
    if age < 16.61:
        return "полнолуние"
    if age < 20.30:
        return "убывающая луна"
    if age < 22.15:
        return "последняя четверть"
    if age < 27.68:
        return "старая луна"
    return "новолуние"


def sun_progress(day: date, lat: float, lon: float, now=None, tz=None) -> dict:
    """Данные для карточки Солнца и прогресс от рассвета до текущего момента."""
    tz = _tz(tz)
    now = now or datetime.now(tz)
    if now.tzinfo is None:
        now = now.replace(tzinfo=tz)
    else:
        now = now.astimezone(tz)
    if now.date() != day:
        now = datetime.combine(day, now.timetz().replace(tzinfo=None), tzinfo=tz)

    times = solar_times(lat, lon, day, tz)
    dawn = times["dawn"]
    dusk = times["dusk"]
    progress = 0.0
    if dawn and dusk and dusk > dawn:
        progress = (now - dawn).total_seconds() / (dusk - dawn).total_seconds()
    elif dawn and not dusk:
        progress = 0.0
    elif dusk and not dawn:
        progress = 1.0
    times["progress"] = max(0.0, min(1.0, progress))
    times["now"] = now
    return times


def clock_text(value: datetime | None) -> str:
    return value.strftime("%H:%M") if value else "—"


def duration_text(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    total = max(0, int(round(seconds)))
    hours, remainder = divmod(total, 3600)
    minutes = remainder // 60
    return f"{hours} ч {minutes:02d} мин"
