"""Напоминания об активности рыбы.

Локальное напоминание работает, пока приложение запущено. На Android для
фоновых уведомлений позже понадобится планировщик ОС; здесь общая логика
расчёта и отправки уже отделена от UI.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

from utils import preferences

CAL_PATH = Path(__file__).parent.parent / "data" / "fish_calendar.json"

_MONTHS = (
    "январь",
    "февраль",
    "март",
    "апрель",
    "май",
    "июнь",
    "июль",
    "август",
    "сентябрь",
    "октябрь",
    "ноябрь",
    "декабрь",
)

_LEVELS = {
    "high": "Высокая",
    "medium": "Средняя",
    "low": "Низкая",
}


def _fish_data() -> list[dict]:
    try:
        data = json.loads(CAL_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [item for item in data if isinstance(item, dict)]


HIGH_SHARE = 0.5
MEDIUM_SHARE = 0.25


def activity_for(day: date) -> tuple[str, str]:
    """Возвращает (код, подпись) активности по доле видов в сезоне."""
    month = _MONTHS[day.month - 1]
    fish = _fish_data()
    if not fish:
        return "low", _LEVELS["low"]
    active = [item for item in fish if month in (item.get("months") or [])]
    share = len(active) / len(fish)
    if share >= HIGH_SHARE:
        return "high", _LEVELS["high"]
    if share >= MEDIUM_SHARE:
        return "medium", _LEVELS["medium"]
    return "low", _LEVELS["low"]


def _parse_time(value: str) -> tuple[int, int] | None:
    try:
        parsed = datetime.strptime(value, "%H:%M")
    except (TypeError, ValueError):
        return None
    return parsed.hour, parsed.minute


def _send(title: str, message: str, sound: bool, vibration: bool) -> None:
    try:
        from plyer import notification

        notification.notify(
            title=title,
            message=message,
            app_name="На Якоре",
            timeout=10,
        )
        return
    except Exception:
        pass

    # На десктопе plyer часто недоступен — показываем хотя бы toast.
    try:
        from kivymd.toast import toast

        toast(message)
    except Exception:
        pass


def notify_if_due(now: datetime | None = None) -> str | None:
    """Проверяет расписание и отправляет одно напоминание в день."""
    now = now or datetime.now()
    settings = preferences.notifications()
    if not settings.get("fish_activity"):
        return None

    parsed = _parse_time(str(settings.get("time") or ""))
    if parsed is None:
        return None
    hour, minute = parsed
    if (now.hour, now.minute) < (hour, minute):
        return None

    today = now.date().isoformat()
    if preferences.last_reminder() == today:
        return None

    days_before = int(settings.get("days_before") or 0)
    target = now.date() + timedelta(days=days_before)
    level, label = activity_for(target)
    if level != "high":
        return None

    if days_before <= 0:
        message = "Сегодня высокая активность рыбы — хороший день для рыбалки."
    elif days_before == 1:
        message = "Завтра высокая активность рыбы — стоит собрать снасти."
    else:
        message = (
            f"Через {days_before} дн. ожидается высокая активность рыбы."
        )

    _send(
        "На Якоре",
        message,
        bool(settings.get("sound")),
        bool(settings.get("vibration")),
    )
    preferences.mark_reminder_sent(today)
    return message
