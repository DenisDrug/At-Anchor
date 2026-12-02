"""Экран уведомлений об активности рыбы."""

from datetime import time as time_type

from kivy.uix.screenmanager import Screen
from kivymd.toast import toast
from kivymd.uix.menu import MDDropdownMenu
from kivymd.uix.pickers import MDTimePicker

from utils import preferences


class NotificationsScreen(Screen):
    _loading = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._menu = None

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        settings = preferences.notifications()
        self._loading = True
        try:
            self.ids.fish_activity.active = bool(
                settings["fish_activity"]
            )
            self.ids.sound.active = bool(settings["sound"])
            self.ids.vibration.active = bool(settings["vibration"])
        finally:
            self._loading = False

        self.ids.days_value.value = self._days_label(
            int(settings["days_before"])
        )
        self.ids.time_value.value = str(settings["time"])

    @staticmethod
    def _days_label(days: int) -> str:
        if days <= 0:
            return "В день события"
        if days == 1:
            return "За 1 день"
        return f"За {days} дн."

    def toggle(self, key: str, value: bool):
        if self._loading:
            return
        preferences.save_notifications({key: value})

    def open_days(self, caller):
        if self._menu is not None:
            self._menu.dismiss()
        items = []
        for days in (0, 1, 3, 5, 7):
            items.append(
                {
                    "viewclass": "OneLineListItem",
                    "text": self._days_label(days),
                    "on_release": lambda days=days: self.choose_days(days),
                }
            )
        self._menu = MDDropdownMenu(
            caller=caller,
            items=items,
            width_mult=4,
        )
        self._menu.open()

    def choose_days(self, days: int):
        preferences.save_notifications({"days_before": int(days)})
        self.ids.days_value.value = self._days_label(days)
        if self._menu is not None:
            self._menu.dismiss()

    def open_time(self):
        picker = MDTimePicker()
        current = preferences.notifications().get("time", "17:00")
        try:
            hour, minute = [int(part) for part in str(current).split(":")]
            picker.set_time([f"{hour:02d}", f"{minute:02d}"])
        except (TypeError, ValueError):
            pass
        picker.bind(on_save=self._save_time)
        picker.open()

    def _save_time(self, _instance, value):
        if isinstance(value, time_type):
            text = value.strftime("%H:%M")
        else:
            text = str(value)
        preferences.save_notifications({"time": text})
        self.ids.time_value.value = text
        toast(f"Время уведомления: {text}")
