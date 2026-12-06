"""Календарь активности рыбы по месяцам."""

import json
import pathlib
from datetime import date

from kivy.properties import StringProperty
from kivy.uix.screenmanager import Screen

from ui.components import SeaCard
from utils.reminders import activity_for

CAL_PATH = pathlib.Path(__file__).parent.parent / "data" / "fish_calendar.json"

_HINTS = {
    "high": "Отличный день: рыба активна, стоит ехать на водоём.",
    "medium": "Умеренная активность: попробуйте проверенные точки.",
    "low": "Спокойный день: рыба малоактивна, лучше подготовить снасти.",
}


class FishCard(SeaCard):
    name = StringProperty("")
    months = StringProperty("")
    bait = StringProperty("")
    spots = StringProperty("")
    description = StringProperty("")


class FishCalendarScreen(Screen):
    fish_data = json.loads(CAL_PATH.read_text(encoding="utf-8"))
    activity_level = StringProperty("low")
    activity_label = StringProperty("")
    activity_hint = StringProperty("")
    today_text = StringProperty("")

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        today = date.today()
        level, label = activity_for(today)
        self.activity_level = level
        self.activity_label = label
        self.activity_hint = _HINTS.get(level, "")
        self.today_text = today.strftime("%d.%m.%Y")

        container = self.ids.list
        container.clear_widgets()
        for fish in self.fish_data:
            container.add_widget(
                FishCard(
                    name=fish.get("name") or "",
                    months=", ".join(fish.get("months") or []),
                    bait=", ".join(fish.get("bait") or []),
                    spots=", ".join(fish.get("spots") or []),
                    description=fish.get("description") or "",
                )
            )
