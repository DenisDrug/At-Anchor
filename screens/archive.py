import json

from kivy.uix.screenmanager import Screen
from kivymd.toast import toast
from kivymd.uix.pickers import MDDatePicker

from utils.db import get_note_by_date


class ArchiveScreen(Screen):
    def open_calendar(self):
        date_dialog = MDDatePicker()
        date_dialog.bind(on_save=self._on_date_selected)
        date_dialog.open()

    def _on_date_selected(self, _instance, value, _date_range):
        self.show_note(value)

    def show_note(self, date_):
        notes = get_note_by_date(str(date_))
        if not notes:
            toast("Нет записи")
            return

        note = notes[0]  # если несколько, берём 1-ю
        weather = self._parse_weather(note["weather_json"])

        self.ids.note_label.text = (
            f"Локация: {note['location']}\n"
            f"Время: {note['time']}\n"
            f"Снасть: {note['tackle']}\n"
            f"Наживка: {note['bait']}\n"
            f"Прикормка: {note['groundbait']}\n"
            f"{self._catch_text(note)}\n"
            f"Описание:\n{note['description']}\n\n"
            f"Погода:\n{self._weather_text(weather)}"
        )
        # Показ фото/видео (если нужно) через Image / VideoPlayer

    @staticmethod
    def _catch_text(note) -> str:
        fish = note["fish"] or ""
        count = int(note["fish_count"] or 0)
        weight = float(note["weight_kg"] or 0.0)
        if not fish and not count and not weight:
            return "Улов: —"
        parts = [f"Улов: {fish or 'рыба не указана'}"]
        if count:
            parts.append(f"{count} шт.")
        if weight:
            parts.append(f"{weight:g} кг")
        return ", ".join(parts)

    @staticmethod
    def _parse_weather(raw) -> dict:
        if not raw:
            return {}
        try:
            value = json.loads(raw)
        except (TypeError, ValueError):
            return {}
        return value if isinstance(value, dict) else {}

    @staticmethod
    def _weather_text(weather: dict) -> str:
        items = weather.get("weather")
        if not isinstance(items, list) or not items:
            return ""
        current = items[0]
        return current.get("description", "") if isinstance(current, dict) else ""
