"""Кастомные виджеты в стиле макета at-anchor."""

import math

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, Mesh
from kivy.metrics import dp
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
    subtitle = StringProperty("")
    screen = StringProperty("")
    active = BooleanProperty(False)
    locked = BooleanProperty(False)


class LoginButton(ButtonBehavior, MDBoxLayout):
    """Квадратная янтарная кнопка входа в шапке меню."""

    icon = StringProperty("login-variant")
    action = ObjectProperty(None, allownone=True)


class PasswordField(MDBoxLayout):
    """Поле пароля с кнопкой «глаз».

    Write fields use a plain TextInput on purpose: MDTextField draws its
    background and hint through KivyMD canvas instructions that lose their
    position inside a scroll view on some devices.
    """

    text = StringProperty("")
    hint_text = StringProperty("Пароль")
    error = BooleanProperty(False)
    visible = BooleanProperty(False)


class AuthFooter(MDBoxLayout):
    """Строка «Нет аккаунта? Зарегистрироваться»."""

    hint = StringProperty("")
    action_text = StringProperty("")
    action = ObjectProperty(None, allownone=True)


class AstroStat(MDBoxLayout):
    """Подпись и значение для карточек Солнца и Луны."""

    label = StringProperty("")
    value = StringProperty("")
    align = StringProperty("left")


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

    def on_touch_down(self, touch):
        # MDSwitch's built-in hit area is close to the thumb on some devices.
        # Capture taps across the whole trailing control area instead.
        if self.collide_point(*touch.pos) and touch.x >= self.right - dp(76):
            self.active = not self.active
            return True
        return super().on_touch_down(touch)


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


class GuestAccountButton(SeaButton):
    """Кнопка входа, которая захватывает касание внутри всей своей области."""

    def on_touch_down(self, touch):
        # Не отдаём касание ScrollView и не ждём отпускания: на узких
        # карточках он мог перехватывать короткое нажатие.
        if self.disabled or touch.is_mouse_scrolling:
            return False
        if not self.collide_point(*touch.pos) or self in touch.ud:
            return False

        touch.grab(self)
        touch.ud[self] = True
        self.last_touch = touch
        self._do_press()
        self.dispatch("on_press")
        return True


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


class MoonArc(Widget):
    """Дуга Луны: пунктирный путь, прогресс и светящийся серп."""

    progress = NumericProperty(0.0)
    track_color = ColorProperty([0.14, 0.28, 0.37, 1])
    accent_color = ColorProperty([0.24, 0.81, 0.75, 1])
    moon_color = ColorProperty([0.91, 0.95, 0.96, 1])
    surface_color = ColorProperty([0.08, 0.13, 0.17, 1])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(
            pos=self._redraw,
            size=self._redraw,
            progress=self._redraw,
            track_color=self._redraw,
            accent_color=self._redraw,
            moon_color=self._redraw,
            surface_color=self._redraw,
        )
        Clock.schedule_once(self._redraw, 0)

    def _point(self, t: float) -> tuple[float, float]:
        pad = dp(8)
        width = max(self.width - 2 * pad, 1)
        height = max(self.height - 2 * pad, 1)
        x = self.x + pad + width * t
        y = self.y + pad + height * (0.14 + 0.68 * math.sin(math.pi * t))
        return x, y

    def _redraw(self, *_args):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return

        with self.canvas:
            Color(rgba=self.track_color)
            segments = 28
            for index in range(segments):
                if index % 2:
                    continue
                start = self._point(index / segments)
                end = self._point((index + 1) / segments)
                Line(points=[*start, *end], width=dp(1))

            progress = max(0.0, min(1.0, float(self.progress)))
            if progress > 0.01:
                points = []
                for index in range(33):
                    t = progress * index / 32
                    points.extend(self._point(t))
                Color(rgba=self.accent_color)
                Line(points=points, width=dp(2), joint="round", cap="round")

            x, y = self._point(progress)
            Color(rgba=self.accent_color[:3] + [0.18])
            Ellipse(
                pos=(x - dp(12), y - dp(12)),
                size=(dp(24), dp(24)),
            )
            Color(rgba=self.moon_color)
            Ellipse(
                pos=(x - dp(7), y - dp(7)),
                size=(dp(14), dp(14)),
            )
            Color(rgba=self.surface_color)
            Ellipse(
                pos=(x - dp(3), y - dp(5)),
                size=(dp(12), dp(12)),
            )


class SunDial(Widget):
    """Круг «день/ночь» с солнцем на дуге."""

    progress = NumericProperty(0.0)
    start_hour = NumericProperty(8.5)
    end_hour = NumericProperty(12.0)
    border_color = ColorProperty([0.24, 0.81, 0.75, 1])
    day_color = ColorProperty([0.18, 0.40, 0.51, 1])
    night_color = ColorProperty([0.03, 0.08, 0.11, 1])
    sun_color = ColorProperty([0.96, 0.71, 0.27, 1])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(
            pos=self._redraw,
            size=self._redraw,
            progress=self._redraw,
            start_hour=self._redraw,
            end_hour=self._redraw,
            border_color=self._redraw,
            day_color=self._redraw,
            night_color=self._redraw,
            sun_color=self._redraw,
        )
        Clock.schedule_once(self._redraw, 0)

    def _redraw(self, *_args):
        self.canvas.clear()
        if self.width <= 0 or self.height <= 0:
            return

        radius = max(min(self.width, self.height) / 2 - dp(8), 1)
        cx, cy = self.center_x, self.center_y
        with self.canvas:
            Color(rgba=self.night_color)
            Ellipse(pos=(cx - radius, cy - radius), size=(radius * 2,) * 2)

            vertices = [cx, cy, 0, 0]
            for index in range(33):
                angle = math.pi * index / 32
                vertices.extend(
                    [
                        cx + radius * math.cos(angle),
                        cy + radius * math.sin(angle),
                        0,
                        0,
                    ]
                )
            Color(rgba=self.day_color)
            Mesh(vertices=vertices, mode="triangle_fan")

            Color(rgba=self.border_color)
            Line(
                circle=(cx, cy, radius, 0, 360),
                width=dp(1.5),
            )
            Line(
                points=[cx - radius, cy, cx + radius, cy],
                width=dp(1),
            )

            start = float(self.start_hour)
            end = float(self.end_hour)
            hour = start + (end - start) * max(0.0, min(1.0, float(self.progress)))
            angle = math.radians(-90.0 - hour / 24.0 * 360.0)
            sx = cx + radius * math.cos(angle)
            sy = cy + radius * math.sin(angle)
            Color(rgba=self.sun_color)
            Ellipse(
                pos=(sx - dp(5), sy - dp(5)),
                size=(dp(10), dp(10)),
            )
            for ray in range(8):
                ray_angle = angle + ray * math.pi / 4
                Line(
                    points=[
                        sx + dp(7) * math.cos(ray_angle),
                        sy + dp(7) * math.sin(ray_angle),
                        sx + dp(10) * math.cos(ray_angle),
                        sy + dp(10) * math.sin(ray_angle),
                    ],
                    width=dp(1.2),
                )
