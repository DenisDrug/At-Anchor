"""Фоновая синхронизация, общая для экрана заметки и настроек.

Сеть используется только через ``utils.sync``; этот модуль лишь запускает
синхронизацию в отдельном потоке и не даёт сделать это дважды одновременно.
"""

import threading

from kivy.clock import Clock

from utils.preferences import auto_sync_enabled, backend_url
from utils.sync import sync_notes

_lock = threading.Lock()


def sync_async(callback=None, *, auto: bool = False) -> bool:
    """Запускает синхронизацию в фоне.

    ``auto=True`` означает вызов после сохранения заметки: он пропускается,
    если автосинхронизация отключена или сервер не настроен. Ручной вызов из
    настроек не зависит от флага автосинхронизации.

    Возвращает True, если поток действительно запущен.
    """
    if auto and not auto_sync_enabled():
        return False
    if not backend_url():
        return False
    if not _lock.acquire(blocking=False):
        return False

    def worker() -> None:
        error = None
        result = None
        try:
            result = sync_notes()
        except Exception as exc:  # сеть, БД, ответ сервера
            error = exc
        finally:
            _lock.release()

        if callback is not None:
            Clock.schedule_once(lambda dt: callback(error, result), 0)

    threading.Thread(
        target=worker, daemon=True, name="at-anchor-sync"
    ).start()
    return True


def auto_sync_after_save(callback=None) -> bool:
    """Вызывается после успешной локальной записи заметки."""
    return sync_async(callback, auto=True)
