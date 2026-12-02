"""Кастомные виджеты в стиле макета at-anchor."""

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line
from kivy.properties import (
    BooleanProperty,
    ColorProperty,
    ListProperty,
    NumericProperty,
    ObjectProperty,
    StringProperty,
)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivymd.uix.boxlayout import MDBoxLayout


class SeaCard(MDBoxLayout):
    """Карточка с фоном surface и тонкой рамкой border."""

    fixed_height = NumericProperty(0)


class SectionLabel(Label):
    """Заголовок секции: маленький, разреженный, приглушённый."""


class SeaTopBar(MDBoxLayout):
    title = StringProperty("")
    back = BooleanProperty(False)
    back_screen = StringProperty("settings")
    right_icon = StringProperty("")
    right_action = ObjectProperty(None, allownone=True)


class NavItem(ButtonBehavior, MDBoxLayout):
    icon = StringProperty("")
    text = StringProperty("")
    screen = StringProperty("")
    active = BooleanProperty(False)


class SettingRow(ButtonBehavior, MDBoxLayout):
    icon = StringProperty("")
    title = StringProperty("")
    subtitle = StringProperty("")
    value = StringProperty("")
    show_chevron = BooleanProperty(True)
    action = ObjectProperty(None, allownone=True)


class ValueRow(ButtonBehavior, MDBoxLayout):
    title = StringProperty("")
    value = StringProperty("")
    action = ObjectProperty(None, allownone=True)


class SwitchRow(MDBoxLayout):
    icon = StringProperty("")
    title = StringProperty("")
    subtitle = StringProperty("")
    active = BooleanProperty(False)


class MetricTile(MDBoxLayout):
    label = StringProperty("")
    value = StringProperty("")


class DayTab(ButtonBehavior, MDBoxLayout):
    text = StringProperty("")
    active = BooleanProperty(False)


class SeaButton(ButtonBehavior, MDBoxLayout):
    text = StringProperty("")
    icon = StringProperty("")
    action = ObjectProperty(None, allownone=True)
    filled = BooleanProperty(True)


class Sparkline(Widget):
    """Простой график температуры без внешних зависимостей."""

    values = ListProperty([])
    line_color = ColorProperty([1, 1, 1, 1])
    line_width = NumericProperty(2)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(
            pos=self._redraw,
            size=self._redraw,
            values=self._redraw,
            line_color=self._redraw,
            line_width=self._redraw,
        )
        Clock.schedule_once(self._redraw, 0)

    def _redraw(self, *_args):
        self.canvas.clear()
        values = [float(value) for value in self.values if value is not None]
        if len(values) < 2 or self.width <= 0 or self.height <= 0:
            return

        low, high = min(values), max(values)
        span = high - low or 1.0
        pad_x = max(self.line_width, 6)
        pad_y = max(self.line_width * 2, 8)
        width = max(self.width - 2 * pad_x, 1)
        height = max(self.height - 2 * pad_y, 1)

        points = []
        for index, value in enumerate(values):
            x = self.x + pad_x + width * index / (len(values) - 1)
            y = self.y + pad_y + height * (value - low) / span
            points.extend([x, y])

        with self.canvas:
            Color(rgba=self.line_color)
            Line(
                points=points,
                width=self.line_width,
                joint="round",
                cap="round",
            )
            for index in range(0, len(points), 2):
                x, y = points[index], points[index + 1]
                Ellipse(
                    pos=(x - self.line_width, y - self.line_width),
                    size=(self.line_width * 2, self.line_width * 2),
                )
