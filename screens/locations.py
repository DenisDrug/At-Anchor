"""Экран «Локации»: сводка мест, где уже были уловы."""

from kivy.metrics import dp
from kivy.properties import ObjectProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast

from ui.components import SeaCard
from utils.db import locations as fetch_locations


def _plural(value: int, one: str, few: str, many: str) -> str:
    value = abs(int(value))
    if 11 <= value % 100 <= 19:
        return many
    if value % 10 == 1:
        return one
    if 2 <= value % 10 <= 4:
        return few
    return many


def _date_text(value: str) -> str:
    raw = str(value or "").strip()
    parts = raw.split("-")
    if len(parts) == 3 and all(part.isdigit() for part in parts):
        return f"{parts[2]}.{parts[1]}.{parts[0]}"
    return raw


class LocationCard(ButtonBehavior, SeaCard):
    """Карточка места: сколько уловов и когда был последний."""

    name = StringProperty("")
    meta = StringProperty("")
    last = StringProperty("")
    action = ObjectProperty(None, allownone=True)


class LocationsScreen(Screen):
    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        rows = fetch_locations()
        container = self.ids.locations_list
        container.clear_widgets()

        if not rows:
            self.ids.summary.text = "Локации"
            self.ids.empty.opacity = 1
            self.ids.empty.height = dp(120)
            return

        self.ids.summary.text = f"Места · {len(rows)}"
        self.ids.empty.opacity = 0
        self.ids.empty.height = 0

        for row in rows:
            catches = int(row.get("catches") or 0)
            fish = int(row.get("fish_count") or 0)
            parts = [
                f"{catches} {_plural(catches, 'запись', 'записи', 'записей')}"
            ]
            if fish:
                parts.append(f"{fish} {_plural(fish, 'рыба', 'рыбы', 'рыб')}")
            last = _date_text(row.get("last_date") or "")
            card = LocationCard(
                name=str(row.get("location") or ""),
                meta=" · ".join(parts),
                last=f"Последний улов · {last}" if last else "",
            )
            card.action = lambda name=card.name: self.open_location(name)
            container.add_widget(card)

    def open_location(self, name: str):
        archive = self.manager.get_screen("archive")
        if not archive.show_location(name):
            toast("В этом месте пока нет уловов")
            return
        self.manager.current = "archive"
