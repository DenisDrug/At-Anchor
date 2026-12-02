"""Пользовательские настройки: оформление и профиль.

Технические параметры (ключ OpenWeatherMap, адрес backend, токен) сюда не
выводятся. Ключ погоды берётся из окружения или приватного файла, адрес
backend — из окружения или приватного конфигурационного файла.
"""

import shutil
from pathlib import Path

from kivy.app import App
from kivy.properties import StringProperty
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast
from plyer import filechooser

from utils import preferences

_AVATAR_SUFFIXES = {".png", ".jpg", ".jpeg"}


class SettingsScreen(Screen):
    avatar_source = StringProperty("")
    _updating_theme = False

    def on_pre_enter(self, *args):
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

    def _refresh_avatar_status(self):
        self.ids.avatar_status.text = (
            "Аватар выбран" if self.avatar_source else "Аватар не выбран"
        )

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
