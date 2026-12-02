"""Экран выбора единиц измерения."""

from kivymd.toast import toast
from kivymd.uix.menu import MDDropdownMenu
from kivy.uix.screenmanager import Screen

from utils import preferences
from utils import units as unit_utils


class UnitsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._menu = None

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        values = preferences.units()
        for key in unit_utils.UNIT_OPTIONS:
            row = self.ids.get(f"value_{key}")
            if row is not None:
                row.value = unit_utils.label_for(key, values[key])

    def open_units(self, key: str, caller):
        if self._menu is not None:
            self._menu.dismiss()

        items = []
        for value, label in unit_utils.UNIT_OPTIONS[key]:
            items.append(
                {
                    "viewclass": "OneLineListItem",
                    "text": label,
                    "on_release": lambda value=value: self.choose(
                        key, value
                    ),
                }
            )
        self._menu = MDDropdownMenu(
            caller=caller,
            items=items,
            width_mult=4,
        )
        self._menu.open()

    def choose(self, key: str, value: str):
        preferences.set_unit(key, value)
        self.refresh()
        if self._menu is not None:
            self._menu.dismiss()
        toast(f"{unit_utils.UNIT_TITLES[key]}: {unit_utils.label_for(key, value)}")
