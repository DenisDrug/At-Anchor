"""Единицы измерения и форматирование значений из макета."""

from __future__ import annotations

DEFAULT_UNITS = {
    "distance": "km",
    "speed": "kn",
    "temperature": "c",
    "precipitation": "mm",
    "pressure": "hpa",
    "wind": "ms",
    "length": "m",
    "weight": "kg",
}

UNIT_OPTIONS = {
    "distance": [("km", "Километры"), ("mi", "Мили")],
    "speed": [("kn", "Узлы (уз.)"), ("kmh", "Км/ч"), ("ms", "М/с")],
    "temperature": [("c", "Цельсий (°C)"), ("f", "Фаренгейт (°F)")],
    "precipitation": [("mm", "Миллиметры (мм/ч)"), ("in", "Дюймы (in/h)")],
    "pressure": [("hpa", "hPa (mbar)"), ("mmhg", "мм рт. ст."), ("inhg", "inHg")],
    "wind": [("ms", "Метры в секунду (м/с)"), ("kmh", "Км/ч"), ("kn", "Узлы"), ("mph", "Мили/ч")],
    "length": [("m", "Метры"), ("cm", "Сантиметры"), ("ft", "Футы")],
    "weight": [("kg", "Килограммы"), ("g", "Граммы"), ("lb", "Фунты")],
}

UNIT_TITLES = {
    "distance": "Расстояния",
    "speed": "Скорость",
    "temperature": "Температура",
    "precipitation": "Осадки",
    "pressure": "Давление",
    "wind": "Ветер",
    "length": "Длина улова",
    "weight": "Вес улова",
}

_UNIT_LABELS = {
    key: dict(options) for key, options in UNIT_OPTIONS.items()
}

_UNIT_SHORT = {
    "temperature": {"c": "°C", "f": "°F"},
    "pressure": {"hpa": "hPa", "mmhg": "мм рт. ст.", "inhg": "inHg"},
    "wind": {"ms": "м/с", "kmh": "км/ч", "kn": "уз.", "mph": "mph"},
}


def label_for(key: str, value: str) -> str:
    return _UNIT_LABELS.get(key, {}).get(value, value)


def summary(units: dict) -> str:
    """Короткая строка для строки «Единицы измерения» в настройках."""
    parts = []
    for key in ("temperature", "pressure", "wind"):
        value = units.get(key, DEFAULT_UNITS[key])
        parts.append(_UNIT_SHORT[key].get(value, value))
    return " · ".join(parts)


def _number(value: float, digits: int = 1) -> str:
    text = f"{value:.{digits}f}"
    if text.endswith(".0") and digits == 1:
        text = text[:-2]
    return text.replace("-", "−")


def format_temperature(celsius, system: str = "c") -> str:
    if celsius is None:
        return "—"
    value = float(celsius)
    if system == "f":
        return f"{_number(value * 9 / 5 + 32, 1)} °F"
    return f"{_number(value, 1)} °C"


def format_temperature_short(celsius, system: str = "c") -> str:
    if celsius is None:
        return "—"
    value = float(celsius)
    if system == "f":
        value = value * 9 / 5 + 32
    return f"{_number(value, 0)}°"


def format_pressure(hpa, system: str = "hpa") -> str:
    if hpa is None:
        return "—"
    value = float(hpa)
    if system == "mmhg":
        return f"{_number(value * 0.75006, 0)} мм рт. ст."
    if system == "inhg":
        return f"{_number(value * 0.02953, 2)} inHg"
    return f"{_number(value, 0)} hPa"


def format_wind(ms, system: str = "ms") -> str:
    if ms is None:
        return "—"
    value = float(ms)
    if system == "kmh":
        return f"{_number(value * 3.6, 1)} км/ч"
    if system == "kn":
        return f"{_number(value * 1.94384, 1)} уз."
    if system == "mph":
        return f"{_number(value * 2.23694, 1)} mph"
    return f"{_number(value, 1)} м/с"


def format_precipitation(mm, system: str = "mm") -> str:
    if mm is None:
        return "0.0 мм/ч" if system == "mm" else "0.00 in/h"
    value = float(mm)
    if system == "in":
        return f"{_number(value / 25.4, 2)} in/h"
    return f"{_number(value, 1)} мм/ч"


def format_length(cm, system: str = "m") -> str:
    if cm is None or float(cm) <= 0:
        return "—"
    value = float(cm)
    if system == "cm":
        return f"{_number(value, 1)} см"
    if system == "ft":
        return f"{_number(value / 30.48, 2)} фут"
    return f"{_number(value / 100, 2)} м"


def format_weight(kg, system: str = "kg") -> str:
    if kg is None or float(kg) <= 0:
        return "—"
    value = float(kg)
    if system == "g":
        return f"{_number(value * 1000, 0)} г"
    if system == "lb":
        return f"{_number(value * 2.20462, 2)} lb"
    return f"{_number(value, 2)} кг"


def format_distance(km, system: str = "km") -> str:
    if km is None:
        return "—"
    value = float(km)
    if system == "mi":
        return f"{_number(value * 0.621371, 1)} миль"
    return f"{_number(value, 1)} км"
