# screens/weather.py
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast

# --------------------------------------------------------------------
# Пытаемся подключить GPS-бэкенд Plyer.
# На Windows/Linux десктопах он отсутствует – получим None.
# --------------------------------------------------------------------
try:
    from plyer import gps as plyer_gps      # Android/iOS
except ModuleNotFoundError:
    plyer_gps = None                        # Desktop fallback

from utils.weather_api import current_weather

# ― Fallback-координаты (Солигорск). Меняйте при желании.
FALLBACK_LAT = 53.9145278
FALLBACK_LON = 25.2305


class WeatherScreen(Screen):
    """
    Экран «Погода».  На мобильном устройстве берёт координаты GPS,
    на десктопе сразу показывает погоду по фиксированным широте/долготе.
    """

    # --------------------------------------------------------------
    # Жизненный цикл
    # --------------------------------------------------------------
    def on_pre_enter(self, *args):
        if plyer_gps:
            # Мобильная ОС – пробуем запустить GPS
            try:
                plyer_gps.configure(on_location=self._on_location,
                                    on_status=lambda *a: None)
                plyer_gps.start(minTime=1000, minDistance=0)
                return
            except Exception:
                # не получилось запустить GPS → fallback
                pass

        # Десктоп или ошибка GPS
        self._show_weather(FALLBACK_LAT, FALLBACK_LON)

    # --------------------------------------------------------------
    # Колбэк GPS
    # --------------------------------------------------------------
    def _on_location(self, **loc):
        lat, lon = loc.get("lat"), loc.get("lon")
        if lat is None or lon is None:
            toast("Координаты не получены, используем fallback")
            self._show_weather(FALLBACK_LAT, FALLBACK_LON)
        else:
            self._show_weather(lat, lon)

        if plyer_gps:
            plyer_gps.stop()

    # --------------------------------------------------------------
    # Отрисовка на экране
    # --------------------------------------------------------------
    def _show_weather(self, lat: float, lon: float) -> None:
        """
        Запрашивает погоду и обновляет UI.
        """
        try:
            data = current_weather(lat, lon)
        except Exception as e:
            toast(f"Ошибка погоды: {e}")
            return

        # Город, температура, описание
        self.ids.city.text = data.get("name", "")
        self.ids.temp.text = f"{data['main']['temp']:+.1f} °C"
        self.ids.desc.text = data["weather"][0]["description"]

        # Давление: из hPa переводим в мм рт. ст.
        press_hpa = data["main"].get("pressure")
        if press_hpa is not None:
            press_mmhg = int(press_hpa * 0.75006)
            self.ids.press.text = f"Давление: {press_mmhg} мм рт. ст."
        else:
            self.ids.press.text = ""
