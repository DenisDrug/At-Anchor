import json
import pathlib

from kivy.uix.screenmanager import Screen
from kivymd.uix.list import OneLineListItem

CAL_PATH = pathlib.Path(__file__).parent.parent / "data" / "fish_calendar.json"


class FishCalendarScreen(Screen):
    fish_data = json.loads(CAL_PATH.read_text(encoding="utf-8"))

    def on_pre_enter(self, *args):
        container = self.ids.list
        container.clear_widgets()
        for fish in self.fish_data:
            container.add_widget(
                OneLineListItem(
                    text=fish["name"],
                    on_release=lambda x, f=fish: self.show_fish(f),
                )
            )

    def show_fish(self, fish):
        self.ids.info.text = (
            f"{fish['name']}\n"
            f"Лучшие месяцы: {', '.join(fish['months'])}\n"
            f"Наживка: {', '.join(fish['bait'])}\n"
            f"Места: {', '.join(fish['spots'])}"
        )
