from kivy.uix.screenmanager import Screen
from kivymd.uix.pickers import MDDatePicker
from utils.db import get_note_by_date
from kivymd.toast import toast
import json, pathlib


class ArchiveScreen(Screen):
    def open_calendar(self):
        date_dialog = MDDatePicker(callback=self.show_note)
        date_dialog.open()


def show_note(self, date_):
    notes = get_note_by_date(str(date_))
    if not notes:
        toast('Нет записи')
        return
    note = notes[0]  # если несколько, берём 1-ю
    # красивый вывод
    weather = json.loads(note[10]) if note[10] else {}
    self.ids.note_label.text = (f"Локация: {note[3]}\n"
                                f"Время: {note[2]}\nСнасть: {note[4]}\nНаживка:{note[5]}\n"
                                f"Описание:\n{note[7]}\n\nПогода:\n{weather.get('weather', [{}])[0].get('description', '')}"
                                )
    # Показ фото/видео (если нужно) через Image / VideoPlayer
