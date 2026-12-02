# screens/weather.py
import threading

from kivy.clock import Clock
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast

# --------------------------------------------------------------------
# GPS доступен только на мобильных платформах; на десктопе — fallback.
# --------------------------------------------------------------------
from utils.gps import get_gps

plyer_gps = get_gps()

from utils.weather_api import current_weather, has_api_key

# ― Fallback-координаты (Солигорск). Меняйте при желании.
FALLBACK_LAT = 53.9145278
FALLBACK_LON = 25.2305


class WeatherScreen(Screen):
    """
    Экран «Погода».  На мобильном устройстве берёт координаты GPS,
    на десктопе сразу показывает погоду по фиксированным широте/долготе.
    """

    def on_pre_enter(self, *args):
        if not has_api_key():
            self._show_message(
                "Ключ OpenWeatherMap не задан",
                "Погода недоступна: ключ не настроен на устройстве.",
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
                # не получилось запустить GPS → fallback
                pass

        self._show_weather(FALLBACK_LAT, FALLBACK_LON)

    def _on_location(self, **loc):
        lat, lon = loc.get("lat"), loc.get("lon")

        if plyer_gps:
            try:
                plyer_gps.stop()
            except Exception:
                pass

        if lat is None or lon is None:
            toast("Координаты не получены, используем fallback")
            self._show_weather(FALLBACK_LAT, FALLBACK_LON)
        else:
            self._show_weather(lat, lon)

    # ------------------------------------------------------------------
    # Загрузка и отрисовка
    # ------------------------------------------------------------------
    def _show_weather(self, lat: float, lon: float) -> None:
        self._show_message("Загрузка погоды…", "")
        threading.Thread(
            target=self._fetch_weather,
            args=(lat, lon),
            daemon=True,
        ).start()

    def _fetch_weather(self, lat: float, lon: float) -> None:
        try:
            data = current_weather(lat, lon)
        except Exception as exc:
            message = f"Ошибка погоды: {exc}"
            Clock.schedule_once(
                lambda dt, msg=message: self._show_message(
                    "Погода недоступна", msg
                )
            )
            return

        Clock.schedule_once(lambda dt: self._render_weather(data))

    def _render_weather(self, data: dict) -> None:
        self.ids.city.text = data.get("name", "")
        self.ids.temp.text = self._format_temp(data)
        self.ids.desc.text = self._format_description(data)
        self.ids.press.text = self._format_pressure(data)

    def _show_message(self, title: str, detail: str) -> None:
        self.ids.city.text = title
        self.ids.temp.text = ""
        self.ids.desc.text = detail
        self.ids.press.text = ""

    @staticmethod
    def _format_temp(data: dict) -> str:
        temp = (data.get("main") or {}).get("temp")
        return f"{temp:+.1f} °C" if temp is not None else ""

    @staticmethod
    def _format_description(data: dict) -> str:
        items = data.get("weather")
        if not isinstance(items, list) or not items:
            return ""
        current = items[0]
        return current.get("description", "") if isinstance(current, dict) else ""

    @staticmethod
    def _format_pressure(data: dict) -> str:
        press_hpa = (data.get("main") or {}).get("pressure")
        if press_hpa is None:
            return ""
        press_mmhg = int(press_hpa * 0.75006)
        return f"Давление: {press_mmhg} мм рт. ст."
