import json
import threading
from datetime import datetime
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.properties import ObjectProperty
from kivy.uix.screenmanager import Screen
from kivymd.toast import toast
from plyer import camera, filechooser

from utils.db import add_note
from utils.gps import get_gps
from utils.sync_runner import auto_sync_after_save
from utils.weather_api import current_weather, has_api_key

gps = get_gps()


class AddNoteScreen(Screen):
    loc_input = ObjectProperty(None)
    date_input = ObjectProperty(None)
    time_input = ObjectProperty(None)
    tackle_input = ObjectProperty(None)
    bait_input = ObjectProperty(None)
    ground_input = ObjectProperty(None)
    descr_input = ObjectProperty(None)
    fish_input = ObjectProperty(None)
    count_input = ObjectProperty(None)
    weight_input = ObjectProperty(None)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.photo_path = ""
        self.video_path = ""
        self.weather_json = None

    def on_kv_post(self, base_widget):
        # id становятся доступны только после применения KV-правила.
        self.loc_input = self.ids.loc
        self.date_input = self.ids.dt
        self.time_input = self.ids.tm
        self.tackle_input = self.ids.tack
        self.bait_input = self.ids.bt
        self.ground_input = self.ids.gr
        self.descr_input = self.ids.ds
        self.fish_input = self.ids.fish
        self.count_input = self.ids.fish_count
        self.weight_input = self.ids.weight
        self._set_default_datetime()

    def on_pre_enter(self, *args):
        if self.date_input is None or self.time_input is None:
            # Экран добавляется в ScreenManager раньше, чем применяется KV.
            Clock.schedule_once(self._set_default_datetime, 0)
            return
        self._set_default_datetime()

    def _set_default_datetime(self, *args):
        if self.date_input is None or self.time_input is None:
            return
        now = datetime.now()
        if not self.date_input.text:
            self.date_input.text = now.strftime("%Y-%m-%d")
        if not self.time_input.text:
            self.time_input.text = now.strftime("%H:%M")

    # ------------------------------------------------------------------
    # Медиа
    # ------------------------------------------------------------------
    def _media_dir(self) -> Path:
        app = App.get_running_app()
        if app is not None:
            base = Path(app.user_data_dir)
        else:
            base = Path.home() / ".at-anchor"
        media = base / "media"
        media.mkdir(parents=True, exist_ok=True)
        return media

    def _safe_stamp(self) -> str:
        raw = f"{self.date_input.text}_{self.time_input.text}"
        return "".join(
            ch if ch.isalnum() or ch in "-_" else "-" for ch in raw
        )

    def take_photo(self):
        try:
            dest = self._media_dir() / f"photo_{self._safe_stamp()}.jpg"
            camera.take_picture(
                filename=str(dest),
                on_complete=lambda path: self._set_photo(path or str(dest)),
            )
        except Exception as exc:
            toast(f"Камера недоступна: {exc}")

    def _set_photo(self, path):
        self.photo_path = path or ""

    def choose_video(self):
        try:
            filechooser.open_file(
                on_selection=self._set_video,
                filters=[("Video", "*.mp4", "*.avi")],
            )
        except Exception as exc:
            toast(f"Выбор файла недоступен: {exc}")

    def _set_video(self, selection):
        if selection:
            self.video_path = selection[0]

    # ------------------------------------------------------------------
    # Погода OpenWeatherMap
    # ------------------------------------------------------------------
    def grab_weather(self):
        if not has_api_key():
            toast("Ключ OpenWeatherMap не задан. Откройте «Настройки».")
            return

        if gps is None:
            toast("GPS доступен только на телефоне")
            return

        try:
            gps.configure(
                on_location=self._on_location,
                on_status=lambda *a: None,
            )
            gps.start(minTime=1000, minDistance=0)
            toast("Определяем местоположение…")
        except Exception as exc:
            toast(f"GPS недоступен: {exc}")

    def _on_location(self, **loc):
        if gps is not None:
            try:
                gps.stop()
            except Exception:
                pass

        lat, lon = loc.get("lat"), loc.get("lon")
        if lat is None or lon is None:
            toast("Не удалось получить координаты")
            return

        threading.Thread(
            target=self._fetch_weather,
            args=(lat, lon),
            daemon=True,
        ).start()

    def _fetch_weather(self, lat, lon):
        try:
            data = current_weather(lat, lon)
        except Exception as exc:
            message = f"Ошибка погоды: {exc}"
            Clock.schedule_once(lambda dt, msg=message: toast(msg))
            return

        Clock.schedule_once(lambda dt: self._weather_loaded(data))

    def _weather_loaded(self, data):
        self.weather_json = data
        toast("Погода добавлена")

    def _catch_values(self) -> tuple[int, float]:
        """Приводит поля улова к числам; пустые поля означают 0."""
        count_text = (self.count_input.text or "").strip()
        weight_text = (self.weight_input.text or "").strip().replace(",", ".")
        try:
            count = int(count_text) if count_text else 0
            weight = float(weight_text) if weight_text else 0.0
        except ValueError as exc:
            raise ValueError("Количество и вес должны быть числами") from exc
        if count < 0 or weight < 0:
            raise ValueError("Количество и вес не могут быть отрицательными")
        return count, weight

    # ------------------------------------------------------------------
    # Сохранение
    # ------------------------------------------------------------------
    def save(self):
        date_ = self.date_input.text.strip()
        time_ = self.time_input.text.strip()
        if not date_ or not time_:
            toast("Укажите дату и время")
            return

        try:
            fish_count, weight_kg = self._catch_values()
        except ValueError as exc:
            toast(str(exc))
            return

        weather_json = (
            json.dumps(self.weather_json, ensure_ascii=False)
            if self.weather_json
            else None
        )

        try:
            add_note(
                date=date_,
                time=time_,
                location=self.loc_input.text.strip(),
                tackle=self.tackle_input.text.strip(),
                bait=self.bait_input.text.strip(),
                groundbait=self.ground_input.text.strip(),
                description=self.descr_input.text.strip(),
                fish=self.fish_input.text.strip(),
                fish_count=fish_count,
                weight_kg=weight_kg,
                photo=self.photo_path,
                video=self.video_path,
                weather_json=weather_json,
            )
        except Exception as exc:
            toast(f"Не удалось сохранить: {exc}")
            return

        # Сеть не блокирует UI: запись уже лежит в SQLite, а при отсутствии
        # сервера останется в очереди до ручной синхронизации.
        auto_sync_after_save()

        toast("Заметка сохранена")
        self.manager.current = "archive"
