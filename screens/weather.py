# screens/weather.py
import threading
from datetime import datetime

from kivy.clock import Clock
from kivy.properties import ListProperty, NumericProperty, StringProperty
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast

# --------------------------------------------------------------------
# GPS доступен только на мобильных платформах; на десктопе — fallback.
# --------------------------------------------------------------------
from ui.components import DayTab
from utils import preferences
from utils import units as unit_utils
from utils.gps import get_gps
from utils.weather_api import (
    current_weather,
    forecast as fetch_forecast,
    weather_configured,
)

plyer_gps = get_gps()

# ― Fallback-координаты (Солигорск). Меняйте при желании.
FALLBACK_LAT = 53.9145278
FALLBACK_LON = 25.2305

_WEEKDAYS = ("ПН", "ВТ", "СР", "ЧТ", "ПТ", "СБ", "ВС")
_COMPASS = ("С", "СВ", "В", "ЮВ", "Ю", "ЮЗ", "З", "СЗ")


class WeatherScreen(Screen):
    """Погода: текущие условия, прогноз по дням и ветер."""

    graph_values = ListProperty([])
    graph_title = StringProperty("Температура")
    selected_index = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.current_data = {}
        self.forecast_data = {}
        self.days = []

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        if not weather_configured():
            self._show_message(
                "Погода не настроена",
                "Нет подключения к серверу и локального ключа OpenWeatherMap.",
            )
            return

        if plyer_gps:
            try:
                self._show_message("Определяем местоположение…", "")
                plyer_gps.configure(
                    on_location=self._on_location,
                    on_status=lambda *a: None,
                )
                plyer_gps.start(minTime=1000, minDistance=0)
                return
            except Exception:
                pass

        self._load(FALLBACK_LAT, FALLBACK_LON)

    def _on_location(self, **loc):
        lat, lon = loc.get("lat"), loc.get("lon")

        if plyer_gps:
            try:
                plyer_gps.stop()
            except Exception:
                pass

        if lat is None or lon is None:
            toast("Координаты не получены, используем fallback")
            self._load(FALLBACK_LAT, FALLBACK_LON)
        else:
            self._load(lat, lon)

    # ------------------------------------------------------------------
    # Загрузка
    # ------------------------------------------------------------------
    def _load(self, lat: float, lon: float) -> None:
        self._show_message("Загрузка погоды…", "")
        threading.Thread(
            target=self._fetch_weather,
            args=(lat, lon),
            daemon=True,
        ).start()

    def _fetch_weather(self, lat: float, lon: float) -> None:
        current = None
        forecast = None
        current_error = ""
        forecast_error = ""

        try:
            current = current_weather(lat, lon)
        except Exception as exc:
            current_error = str(exc)

        try:
            forecast = fetch_forecast(lat, lon)
        except Exception as exc:
            forecast_error = str(exc)

        Clock.schedule_once(
            lambda dt: self._render(
                current, forecast, current_error, forecast_error
            )
        )

    # ------------------------------------------------------------------
    # Отрисовка
    # ------------------------------------------------------------------
    def _render(self, current, forecast, current_error="", forecast_error=""):
        self.current_data = current if isinstance(current, dict) else {}
        self.forecast_data = forecast if isinstance(forecast, dict) else {}

        if not self.current_data and not self.forecast_data:
            detail = current_error or forecast_error or "Нет данных"
            self._show_message("Погода недоступна", detail)
            return

        self.days = self._build_days(self.forecast_data)
        self._build_tabs()
        self.select_day(0)

    def _build_days(self, forecast: dict) -> list[dict]:
        today = datetime.now().date().isoformat()
        groups: dict[str, list] = {}
        for item in forecast.get("list") or []:
            if not isinstance(item, dict):
                continue
            stamp = str(item.get("dt_txt") or "")
            day = stamp[:10]
            if day:
                groups.setdefault(day, []).append(item)

        days = [{"date": today, "items": groups.pop(today, [])}]
        for day in sorted(groups)[:4]:
            days.append({"date": day, "items": groups[day]})
        return days

    def _build_tabs(self):
        container = self.ids.tabs
        container.clear_widgets()
        for index, day in enumerate(self.days):
            text = "Сегодня" if index == 0 else self._weekday(day["date"])
            tab = DayTab(text=text)
            tab.bind(on_release=lambda *_args, i=index: self.select_day(i))
            container.add_widget(tab)

    @staticmethod
    def _weekday(day: str) -> str:
        try:
            parsed = datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            return day
        return _WEEKDAYS[parsed.weekday()]

    def select_day(self, index: int):
        if not self.days:
            return
        index = max(0, min(index, len(self.days) - 1))
        self.selected_index = index
        for position, tab in enumerate(self.ids.tabs.children):
            # children идут в обратном порядке
            tab_index = len(self.ids.tabs.children) - 1 - position
            tab.active = tab_index == index

        day = self.days[index]
        summary = self._summary(day, index)
        self._render_summary(summary)
        self._render_graph(day, index, summary)
        self._render_wind(summary)

    def _summary(self, day: dict, index: int) -> dict:
        current = self.current_data
        items = day["items"]
        forecast = self.forecast_data

        if index == 0 and current:
            main = current.get("main") or {}
            weather = (current.get("weather") or [{}])[0]
            wind = current.get("wind") or {}
            return {
                "city": current.get("name") or (forecast.get("city") or {}).get("name", ""),
                "temp": main.get("temp"),
                "min": main.get("temp_min"),
                "max": main.get("temp_max"),
                "desc": weather.get("description", ""),
                "pressure": main.get("pressure"),
                "humidity": main.get("humidity"),
                "wind": wind,
                "precip": self._current_precip(current),
                "items": items,
            }

        if not items:
            return {
                "city": (forecast.get("city") or {}).get("name", ""),
                "temp": None,
                "min": None,
                "max": None,
                "desc": "",
                "pressure": None,
                "humidity": None,
                "wind": {},
                "precip": None,
                "items": [],
            }

        noon = min(
            items,
            key=lambda item: abs(
                int(str(item.get("dt_txt") or "00:00:00")[11:13] or 0) - 12
            ),
        )
        main = noon.get("main") or {}
        weather = (noon.get("weather") or [{}])[0]
        temps = [
            (item.get("main") or {}).get("temp")
            for item in items
            if (item.get("main") or {}).get("temp") is not None
        ]
        lows = [
            (item.get("main") or {}).get("temp_min")
            for item in items
            if (item.get("main") or {}).get("temp_min") is not None
        ]
        highs = [
            (item.get("main") or {}).get("temp_max")
            for item in items
            if (item.get("main") or {}).get("temp_max") is not None
        ]
        return {
            "city": (forecast.get("city") or {}).get("name", ""),
            "temp": main.get("temp"),
            "min": min(lows) if lows else (min(temps) if temps else None),
            "max": max(highs) if highs else (max(temps) if temps else None),
            "desc": weather.get("description", ""),
            "pressure": main.get("pressure"),
            "humidity": main.get("humidity"),
            "wind": noon.get("wind") or {},
            "precip": self._forecast_precip(items),
            "items": items,
        }

    @staticmethod
    def _current_precip(data: dict):
        for key in ("rain", "snow"):
            block = data.get(key)
            if isinstance(block, dict):
                value = block.get("1h")
                if value is not None:
                    return float(value)
        return 0.0

    @staticmethod
    def _forecast_precip(items: list):
        values = []
        for item in items:
            for key in ("rain", "snow"):
                block = item.get(key)
                if isinstance(block, dict) and block.get("3h") is not None:
                    values.append(float(block["3h"]) / 3)
        return max(values) if values else 0.0

    def _render_summary(self, summary: dict):
        values = self._units()
        self.ids.city.text = summary["city"] or "—"
        self.ids.temp.text = unit_utils.format_temperature_short(
            summary["temp"], values["temperature"]
        )
        self.ids.desc.text = summary["desc"] or "—"

        if summary["min"] is None or summary["max"] is None:
            self.ids.temp_range.text = ""
        else:
            self.ids.temp_range.text = (
                f"макс {unit_utils.format_temperature_short(summary['max'], values['temperature'])}\n"
                f"мин {unit_utils.format_temperature_short(summary['min'], values['temperature'])}"
            )

        self.ids.precip.value = unit_utils.format_precipitation(
            summary["precip"], values["precipitation"]
        )
        self.ids.pressure.value = unit_utils.format_pressure(
            summary["pressure"], values["pressure"]
        )
        humidity = summary["humidity"]
        self.ids.humidity.value = f"{humidity}%" if humidity is not None else "—"
        self.ids.uv.value = "—"

    def _render_graph(self, day: dict, index: int, summary: dict):
        values = self._units()
        items = day["items"]
        temps = [
            (item.get("main") or {}).get("temp")
            for item in items
            if (item.get("main") or {}).get("temp") is not None
        ]
        if not temps and index == 0 and summary["temp"] is not None:
            temps = [summary["temp"], summary["temp"]]

        self.graph_values = temps
        self.graph_title = (
            "Температура, °C"
            if values["temperature"] == "c"
            else "Температура, °F"
        )
        if items:
            times = [str(item.get("dt_txt") or "")[11:16] for item in items]
            picked = [
                times[0],
                times[len(times) // 4],
                times[len(times) // 2],
                times[3 * len(times) // 4],
            ]
            self.ids.graph_labels.text = " · ".join(picked)
        else:
            self.ids.graph_labels.text = "сейчас"

    def _render_wind(self, summary: dict):
        values = self._units()
        wind = summary.get("wind") or {}
        speed = wind.get("speed")
        gust = wind.get("gust")
        deg = wind.get("deg")
        self.ids.wind_dir.value = self._direction(deg)
        self.ids.wind_speed.value = unit_utils.format_wind(speed, values["wind"])
        self.ids.wind_gust.value = unit_utils.format_wind(gust, values["wind"])

    @staticmethod
    def _direction(deg):
        if deg is None:
            return "—"
        index = int((float(deg) + 22.5) // 45) % 8
        return f"{int(float(deg))}° {_COMPASS[index]}"

    def _units(self):
        return preferences.units()

    def _show_message(self, title: str, detail: str) -> None:
        self.ids.city.text = title
        self.ids.temp.text = ""
        self.ids.desc.text = detail
        self.ids.temp_range.text = ""
        self.ids.precip.value = "—"
        self.ids.pressure.value = "—"
        self.ids.humidity.value = "—"
        self.ids.uv.value = "—"
        self.ids.wind_dir.value = "—"
        self.ids.wind_speed.value = "—"
        self.ids.wind_gust.value = "—"
        self.graph_values = []
        self.ids.graph_labels.text = ""
        self.ids.tabs.clear_widgets()
        self.days = []
