"""Синхронизация локального кэша с Postgres через backend API."""

import json

from utils import api
from utils.db import apply_server_notes, mark_synced, pending_notes
from utils.preferences import backend_url


class SyncError(RuntimeError):
    """Синхронизация невозможна или завершилась ошибкой."""


def _weather_from_row(raw) -> dict | None:
    if not raw:
        return None
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _to_payload(note: dict) -> dict:
    return {
        "client_id": note["client_id"],
        "date": note["date"] or "",
        "time": note["time"] or "",
        "location": note["location"] or "",
        "tackle": note["tackle"] or "",
        "bait": note["bait"] or "",
        "groundbait": note["groundbait"] or "",
        "description": note["description"] or "",
        "fish": note["fish"] or "",
        "fish_count": int(note["fish_count"] or 0),
        "length_cm": float(note["length_cm"] or 0.0),
        "weight_kg": float(note["weight_kg"] or 0.0),
        "photo": note["photo"] or "",
        "video": note["video"] or "",
        "weather": _weather_from_row(note["weather_json"]),
        "deleted": bool(note["deleted"]),
    }


def sync_notes() -> dict[str, int]:
    """Отправляет несинхронизированные заметки и применяет ответ сервера."""
    if not backend_url():
        raise SyncError("Адрес сервера не задан")

    outgoing = [_to_payload(note) for note in pending_notes()]
    data = api.sync_notes(outgoing)

    accepted = [str(item) for item in (data.get("accepted") or [])]
    remote = [item for item in (data.get("notes") or []) if isinstance(item, dict)]

    mark_synced(accepted)
    apply_server_notes(remote)
    return {"pushed": len(accepted), "pulled": len(remote)}
