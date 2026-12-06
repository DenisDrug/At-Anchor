"""Пользовательские настройки: оформление и профиль.

Технические параметры (ключ OpenWeatherMap, адрес backend, токен) сюда не
выводятся. Ключ погоды берётся из окружения или приватного файла, адрес
backend — из окружения или приватного конфигурационного файла.
"""

import shutil
import threading
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.logger import Logger
from kivy.properties import BooleanProperty, StringProperty
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast
from kivymd.uix.button import MDFlatButton
from kivymd.uix.dialog import MDDialog
from plyer import filechooser

from utils import accounts
from utils import preferences
from utils import units as unit_utils
from utils import updater
from utils.sync_runner import sync_async
from utils.theme import palette
from utils.version import VERSION_NAME

_AVATAR_SUFFIXES = {".png", ".jpg", ".jpeg"}


class SettingsScreen(Screen):
    avatar_source = StringProperty("")
    units_summary = StringProperty("")
    notifications_summary = StringProperty("")
    guest = BooleanProperty(True)
    account_name = StringProperty("")
    account_email = StringProperty("")
    version_summary = StringProperty(VERSION_NAME)
    _updating_theme = False

    def on_pre_enter(self, *args):
        self._refresh_account()
        # Программная установка переключателя не должна сохранять настройку
        # и показывать toast — это делает только действие пользователя.
        self._updating_theme = True
        try:
            self.ids.dark_theme.active = preferences.dark_theme_enabled()
        finally:
            self._updating_theme = False

        path = preferences.avatar_path()
        self.avatar_source = path if path and Path(path).is_file() else ""
        self._refresh_avatar_status()
        self._refresh_summaries()

    def _refresh_account(self):
        user = accounts.current_user()
        self.guest = user is None
        self.account_name = str(user["name"]) if user else ""
        self.account_email = str(user["email"]) if user else ""

    def _refresh_summaries(self):
        self.units_summary = unit_utils.summary(preferences.units())
        settings = preferences.notifications()
        if settings.get("fish_activity"):
            self.notifications_summary = (
                f"Активность рыбы · {settings.get('time', '17:00')}"
            )
        else:
            self.notifications_summary = "Выключены"

    def _refresh_avatar_status(self):
        self.ids.avatar_status.text = (
            "Аватар выбран" if self.avatar_source else "Аватар не выбран"
        )

    # ------------------------------------------------------------------
    # Переходы
    # ------------------------------------------------------------------
    def go_units(self):
        self.manager.current = "units"

    def go_notifications(self):
        self.manager.current = "notifications"

    def open_auth(self):
        """Delegate the Settings banner to the root auth navigation method."""
        manager = self.manager
        root = manager.parent if manager is not None else None
        open_auth = getattr(root, "open_auth", None)
        if callable(open_auth):
            open_auth(source="settings")
        else:
            Logger.error("AuthNavigation: SettingsScreen has no root open_auth() handler")

    def logout(self):
        accounts.logout()
        self._refresh_account()
        app = App.get_running_app()
        if app is not None and app.root is not None:
            app.root.refresh_account()
        toast("Вы вышли из аккаунта")

    def sync_now(self):
        if not preferences.backend_url():
            toast("Синхронизация недоступна: сервер не настроен")
            return
        if not sync_async(self._sync_finished):
            toast("Синхронизация уже выполняется")
            return
        toast("Синхронизация…")

    @staticmethod
    def _sync_finished(error, result):
        if error is not None:
            toast(f"Не удалось синхронизировать: {error}")
            return
        pushed = int((result or {}).get("pushed") or 0)
        pulled = int((result or {}).get("pulled") or 0)
        toast(f"Готово: отправлено {pushed}, получено {pulled}")

    # ------------------------------------------------------------------
    # Обновление приложения
    # ------------------------------------------------------------------
    def check_update(self):
        toast("Проверяем обновление…")
        threading.Thread(target=self._check_update_worker, daemon=True).start()

    def _check_update_worker(self):
        info = None
        error = ""
        try:
            info = updater.check_update()
        except Exception as exc:
            error = str(exc)
        Clock.schedule_once(lambda dt: self._update_checked(info, error))

    def _update_checked(self, info, error):
        if error:
            toast(f"Не удалось проверить обновление: {error}")
            return
        if info is None:
            toast("Установлена последняя версия")
            return
        dialog = MDDialog(
            title=f"Доступна версия {info.version_name or info.version_code}",
            text=info.notes or "Скачать и установить новую версию?",
            buttons=[
                MDFlatButton(
                    text="Позже",
                    on_release=lambda *_args: dialog.dismiss(),
                ),
                MDFlatButton(
                    text="Установить",
                    on_release=lambda *_args: self._install_update(info, dialog),
                ),
            ],
        )
        dialog.open()

    def _install_update(self, info, dialog):
        dialog.dismiss()
        try:
            download_id = updater.start_download(info.apk_url)
        except Exception as exc:
            toast(str(exc))
            return
        toast("Скачиваем обновление…")
        updater.wait_for_download(download_id, self._update_finished)

    @staticmethod
    def _update_finished(error):
        if error:
            toast(error)

    # ------------------------------------------------------------------
    # Оформление
    # ------------------------------------------------------------------
    def toggle_theme(self, active):
        if self._updating_theme:
            return
        preferences.save_dark_theme(bool(active))
        app = App.get_running_app()
        if app is not None:
            app.theme_cls.theme_style = "Dark" if active else "Light"
            palette.apply(bool(active))
            Window.clearcolor = palette.bg
        toast("Тёмная тема включена" if active else "Светлая тема включена")

    # ------------------------------------------------------------------
    # Профиль
    # ------------------------------------------------------------------
    def choose_avatar(self):
        try:
            filechooser.open_file(
                on_selection=self._set_avatar,
                filters=[("Изображения", "*.png", "*.jpg", "*.jpeg")],
            )
        except Exception as exc:
            toast(f"Выбор файла недоступен: {exc}")

    def _set_avatar(self, selection):
        if not selection:
            return

        source = Path(selection[0])
        if not source.is_file():
            toast("Файл не найден")
            return

        suffix = source.suffix.lower()
        if suffix not in _AVATAR_SUFFIXES:
            suffix = ".jpg"

        media = preferences.user_data_dir() / "media"
        media.mkdir(parents=True, exist_ok=True)
        destination = media / f"avatar{suffix}"
        try:
            shutil.copy2(source, destination)
            for old in media.glob("avatar.*"):
                if old != destination:
                    old.unlink(missing_ok=True)
        except OSError as exc:
            toast(f"Не удалось сохранить аватар: {exc}")
            return

        preferences.save_avatar_path(str(destination))
        self.avatar_source = str(destination)
        self._refresh_avatar_status()
        toast("Аватар обновлён")

    def clear_avatar(self):
        preferences.save_avatar_path("")
        self.avatar_source = ""
        self._refresh_avatar_status()
        toast("Аватар удалён")
