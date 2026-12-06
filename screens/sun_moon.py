"""Экран «Солнце и луна» с анимацией при открытии."""

from datetime import date, datetime, timedelta
from functools import partial

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.properties import NumericProperty, StringProperty
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast

from ui.components import DayTab
from utils import astro, location, preferences

_WEEKDAYS = ("ПН", "ВТ", "СР", "ЧТ", "ПТ", "СБ", "ВС")


class SunMoonScreen(Screen):
    city = StringProperty("")
    phase = StringProperty("")
    distance_text = StringProperty("—")
    illumination_text = StringProperty("—")
    age_text = StringProperty("—")
    moon_rise_text = StringProperty("—")
    moon_set_text = StringProperty("—")
    moon_progress = NumericProperty(0.0)
    sun_progress = NumericProperty(0.0)
    sun_start_hour = NumericProperty(6.0)
    sun_end_hour = NumericProperty(12.0)
    sunrise_text = StringProperty("—")
    sunset_text = StringProperty("—")
    dawn_text = StringProperty("—")
    dusk_text = StringProperty("—")
    noon_text = StringProperty("—")
    midnight_text = StringProperty("—")
    day_text = StringProperty("—")
    night_text = StringProperty("—")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._today = date.today()
        self._days = []
        self._selected = 0
        self._animations = []
        self._anim_token = 0
        self._place = None

    def on_pre_enter(self, *args):
        self._anim_token += 1
        self._today = date.today()
        self._days = [
            self._today + timedelta(days=offset) for offset in range(-2, 3)
        ]
        self._selected = 2
        self._place = preferences.last_place()
        if self._place is None:
            self.city = "Определяем место…"
        self._build_tabs()
        self._render(animate=True)
        self._resolve_name()
        self.refresh_location(notify=False)

    def on_pre_leave(self, *args):
        self._anim_token += 1
        self._stop_animations()

    # ------------------------------------------------------------------
    # Вкладки
    # ------------------------------------------------------------------
    def _build_tabs(self):
        container = self.ids.tabs
        container.clear_widgets()
        for index, day in enumerate(self._days):
            text = (
                "Сегодня"
                if day == self._today
                else _WEEKDAYS[day.weekday()]
            )
            tab = DayTab(text=text)
            tab.size_hint = (1, None)
            tab.height = dp(34)
            tab.bind(on_release=lambda *_args, i=index: self.select_day(i))
            container.add_widget(tab)
        self._update_tabs()

    def _update_tabs(self):
        children = list(self.ids.tabs.children)
        for position, tab in enumerate(children):
            tab.active = len(children) - 1 - position == self._selected

    def select_day(self, index: int):
        if not self._days:
            return
        self._selected = max(0, min(index, len(self._days) - 1))
        self._update_tabs()
        self._render(animate=False)

    # ------------------------------------------------------------------
    # Расчёт и отрисовка
    # ------------------------------------------------------------------
    def _render(self, animate: bool):
        if not self._days or self._place is None:
            return
        lat, lon = self._place
        day = self._days[self._selected]
        tz = datetime.now().astimezone().tzinfo
        now = datetime.now(tz)
        if day != self._today:
            now = datetime.combine(
                day, now.timetz().replace(tzinfo=None), tzinfo=tz
            )

        moon = astro.moon_info(lat, lon, day, now=now, tz=tz)
        sun = astro.sun_progress(day, lat, lon, now=now, tz=tz)

        self.city = self._place_label(lat, lon)
        self.phase = str(moon["phase"])
        self.distance_text = f"{moon['distance_km']:,.0f} км".replace(",", " ")
        self.illumination_text = (
            f"{moon['illumination'] * 100:.1f}%".replace(".", ",")
        )
        self.age_text = f"{moon['age_days']:.1f} дня".replace(".", ",")
        self.moon_rise_text = astro.clock_text(moon["rise"])
        self.moon_set_text = astro.clock_text(moon["set"])

        self.sunrise_text = astro.clock_text(sun["sunrise"])
        self.sunset_text = astro.clock_text(sun["sunset"])
        self.dawn_text = astro.clock_text(sun["dawn"])
        self.dusk_text = astro.clock_text(sun["dusk"])
        self.noon_text = astro.clock_text(sun["noon"])
        self.midnight_text = astro.clock_text(sun["midnight"])
        self.day_text = astro.duration_text(sun["day_seconds"])
        self.night_text = astro.duration_text(sun["night_seconds"])

        self.sun_start_hour, self.sun_end_hour = self._sun_window(sun, now)
        target = float(moon["progress"])

        self._stop_animations()
        if animate:
            self.moon_progress = 0.0
            self.sun_progress = 0.0
            token = self._anim_token
            Clock.schedule_once(
                lambda _dt: self._start_animation(target, token), 0.05
            )
        else:
            self.moon_progress = target
            self.sun_progress = 1.0

    def _sun_window(self, sun: dict, now: datetime) -> tuple[float, float]:
        dawn = sun["dawn"]
        dusk = sun["dusk"]
        if dawn and dusk:
            if now < dawn:
                hour = _hour(now)
                return hour, hour
            if now > dusk:
                return _hour(dawn), _hour(dusk)
            return _hour(dawn), _hour(now)
        if dawn:
            return _hour(dawn), _hour(now)
        if dusk:
            return _hour(now), _hour(dusk)
        return 6.0, _hour(now)

    def _start_animation(self, target: float, token: int):
        if token != self._anim_token:
            return
        moon = Animation(moon_progress=target, d=4.0, t="out_quad")
        sun = Animation(sun_progress=1.0, d=4.0, t="out_quad")
        moon.start(self)
        sun.start(self)
        self._animations = [moon, sun]

    def _stop_animations(self):
        for animation in self._animations:
            animation.stop(self)
        self._animations = []

    # ------------------------------------------------------------------
    # Местоположение
    # ------------------------------------------------------------------
    def refresh_location(self, notify: bool = True):
        if notify:
            toast("Определяем местоположение…")
            location.locate_gps(partial(self._on_place, notify=notify))
        else:
            location.locate(partial(self._on_place, notify=notify))

    def _on_place(self, place, note="", notify=True):
        if place is None:
            self.city = "Место не определено"
            toast(note)
            return
        self._place = place
        self._render(animate=False)
        self._resolve_name()
        if note:
            toast(note)
        elif notify:
            toast("Место обновлено")

    def _place_label(self, lat: float, lon: float) -> str:
        name = preferences.last_place_name()
        if name and preferences.last_place() == (lat, lon):
            return name
        return _place_title(lat, lon)

    def _resolve_name(self):
        if self._place is None or preferences.last_place_name():
            return
        location.resolve_name(self._place, self._on_name)

    def _on_name(self, place, name):
        if name and place == self._place == preferences.last_place():
            self.city = name


def _place_title(lat: float, lon: float) -> str:
    return f"{lat:.2f}; {lon:.2f}".replace(".", ",")


def _hour(value: datetime) -> float:
    return value.hour + value.minute / 60.0 + value.second / 3600.0
