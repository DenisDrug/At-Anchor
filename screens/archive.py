from pathlib import Path

from kivy.metrics import dp
from kivy.properties import ObjectProperty, StringProperty
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast
from kivymd.uix.button import MDFlatButton
from kivymd.uix.dialog import MDDialog
from kivymd.uix.pickers import MDDatePicker

from ui.components import SeaCard
from utils import preferences
from utils import units as unit_utils
from utils.db import delete_note, get_note_by_date, notes_by_location, recent_notes
from utils.sync_runner import auto_sync_after_save


class CatchCard(SeaCard):
    fish = StringProperty("")
    meta = StringProperty("")
    location = StringProperty("")
    description = StringProperty("")
    photo = StringProperty("")
    client_id = StringProperty("")
    delete_callback = ObjectProperty(None, allownone=True)

    def __init__(self, note, **kwargs):
        super().__init__(**kwargs)
        values = preferences.units()
        self.client_id = note["client_id"] or ""
        self.fish = note["fish"] or "Улов"
        parts = [note["date"], note["time"]]
        if int(note["fish_count"] or 0):
            parts.append(f"{int(note['fish_count'])} шт.")
        if float(note["length_cm"] or 0):
            parts.append(unit_utils.format_length(note["length_cm"], values["length"]))
        if float(note["weight_kg"] or 0):
            parts.append(unit_utils.format_weight(note["weight_kg"], values["weight"]))
        self.meta = " · ".join(part for part in parts if part)
        self.location = note["location"] or ""
        self.description = note["description"] or ""
        photo = note["photo"] or ""
        self.photo = photo if photo and Path(photo).is_file() else ""


class ArchiveScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._location_filter = ""
        self._date_filter = ""

    def on_pre_enter(self, *args):
        if self._location_filter:
            self._show_location(self._location_filter)
        else:
            self.show_recent()

    def add_catch(self):
        self.manager.current = "add"

    def open_calendar(self):
        date_dialog = MDDatePicker()
        date_dialog.bind(on_save=self._on_date_selected)
        date_dialog.open()

    def _on_date_selected(self, _instance, value, _date_range):
        self.show_note(value)

    def show_recent(self):
        self._location_filter = ""
        self._date_filter = ""
        notes = recent_notes()
        self.ids.summary.text = (
            f"Все уловы · {len(notes)}" if notes else "Все уловы"
        )
        self._render(notes)

    def show_note(self, date_):
        self._location_filter = ""
        self._date_filter = str(date_)
        notes = get_note_by_date(str(date_))
        if not notes:
            toast("Нет записи")
            return
        self.ids.summary.text = str(date_)
        self._render(notes)

    def show_location(self, location: str) -> bool:
        """Показывает все уловы выбранного места."""
        notes = notes_by_location(location)
        if not notes:
            return False
        self._location_filter = str(location)
        self._date_filter = ""
        self.ids.summary.text = str(location)
        self._render(notes)
        return True

    def _show_location(self, location: str):
        notes = notes_by_location(location)
        if not notes:
            self._location_filter = ""
            self.show_recent()
            return
        self.ids.summary.text = str(location)
        self._render(notes)

    def confirm_delete(self, client_id: str):
        dialog = MDDialog(
            title="Удалить улов?",
            text="Запись удалится с этого телефона и с сервера при синхронизации.",
            buttons=[
                MDFlatButton(
                    text="Отмена",
                    on_release=lambda *_args: dialog.dismiss(),
                ),
                MDFlatButton(
                    text="Удалить",
                    on_release=lambda *_args: self._delete(client_id, dialog),
                ),
            ],
        )
        dialog.open()

    def _delete(self, client_id: str, dialog):
        dialog.dismiss()
        delete_note(client_id)
        auto_sync_after_save()
        toast("Улов удалён")
        self._reload()

    def _reload(self):
        if self._location_filter:
            self._show_location(self._location_filter)
        elif self._date_filter:
            notes = get_note_by_date(self._date_filter)
            if notes:
                self.ids.summary.text = self._date_filter
                self._render(notes)
            else:
                self.show_recent()
        else:
            self.show_recent()

    def _render(self, notes):
        container = self.ids.notes
        container.clear_widgets()
        if not notes:
            self.ids.empty.opacity = 1
            self.ids.empty.height = dp(120)
            return

        self.ids.empty.opacity = 0
        self.ids.empty.height = 0
        for note in notes:
            container.add_widget(CatchCard(note, delete_callback=self.confirm_delete))
