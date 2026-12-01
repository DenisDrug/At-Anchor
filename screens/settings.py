from kivy.uix.screenmanager import Screen
from kivymd.toast import toast

from utils.db import note_count, pending_notes
from utils.preferences import (
    auto_sync_enabled,
    backend_token,
    backend_url,
    save_auto_sync,
    save_backend,
)
from utils.sync_runner import sync_async
from utils.weather_api import api_key_source, clear_api_key, save_api_key


class SettingsScreen(Screen):
    """Настройки: ключ OpenWeatherMap и подключение к backend."""

    _updating_auto_sync = False

    def on_pre_enter(self, *args):
        self.ids.server_input.text = backend_url()
        self.ids.token_input.text = backend_token()
        # Программная установка чекбокса не должна сохранять настройку
        # и показывать toast — это делает только действие пользователя.
        self._updating_auto_sync = True
        try:
            self.ids.auto_sync.active = auto_sync_enabled()
        finally:
            self._updating_auto_sync = False
        self._refresh_status()

    def _refresh_status(self):
        source = api_key_source()
        self.ids.key_status.text = (
            f"Ключ задан: {source}" if source else "Ключ не задан"
        )

        url = backend_url()
        if url:
            self.ids.server_status.text = (
                f"Сервер: {url}\n"
                f"Заметок локально: {note_count()}, "
                f"не отправлено: {len(pending_notes())}"
            )
        else:
            self.ids.server_status.text = (
                "Сервер не настроен — заметки хранятся только на устройстве"
            )

    # ------------------------------------------------------------------
    # OpenWeatherMap
    # ------------------------------------------------------------------
    def save_key(self):
        key = self.ids.key_input.text.strip()
        if not key:
            toast("Введите ключ OpenWeatherMap")
            return

        try:
            save_api_key(key)
        except (OSError, ValueError) as exc:
            toast(f"Не удалось сохранить ключ: {exc}")
            return

        self.ids.key_input.text = ""
        self._refresh_status()
        toast("Ключ сохранён")

    def clear_key(self):
        if clear_api_key():
            toast("Ключ из настроек удалён")
        else:
            toast("В настройках нет сохранённого ключа")
        self._refresh_status()

    # ------------------------------------------------------------------
    # Backend
    # ------------------------------------------------------------------
    def save_server(self):
        url = self.ids.server_input.text.strip().rstrip("/")
        if url and not url.startswith(("http://", "https://")):
            toast("Адрес должен начинаться с http:// или https://")
            return

        try:
            save_backend(url, self.ids.token_input.text)
        except OSError as exc:
            toast(f"Не удалось сохранить адрес: {exc}")
            return

        self._refresh_status()
        toast("Настройки сервера сохранены" if url else "Сервер отключён")

    def toggle_auto_sync(self, active):
        if self._updating_auto_sync:
            return
        save_auto_sync(bool(active))
        toast("Автосинхронизация включена" if active else "Автосинхронизация выключена")

    def sync_now(self):
        if not backend_url():
            toast("Сначала задайте адрес сервера")
            return
        if not sync_async(callback=self._sync_finished):
            toast("Синхронизация уже идёт")
            return
        self.ids.sync_status.text = "Синхронизация…"

    def _sync_finished(self, error, result):
        if error:
            message = f"Ошибка синхронизации: {error}"
            self.ids.sync_status.text = message
            toast(message)
            return

        text = f"Отправлено: {result['pushed']}, всего на сервере: {result['pulled']}"
        self.ids.sync_status.text = text
        self._refresh_status()
        toast("Синхронизировано")
