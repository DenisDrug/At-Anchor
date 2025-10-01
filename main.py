# main.py
from pathlib import Path

from kivy.lang import Builder
from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout          # <-- добавили
from kivymd.uix.toolbar import MDTopAppBar            # noqa: F401 (регистрация)

from utils.db import init_db

# Обязательно импортируем классы экранов,
# чтобы парсер .kv их «узнал»
from screens.add_note import AddNoteScreen
from screens.archive import ArchiveScreen
from screens.weather import WeatherScreen
from screens.fish_calendar import FishCalendarScreen


class RootLayout(MDBoxLayout):                        # <-- новый контейнер
    pass


class FishingDiaryApp(MDApp):
    def build(self):
        self.title = 'На Якоре'
        self.app_dir = Path(__file__).parent.resolve()
        init_db()
        self.theme_cls.primary_palette = 'Blue'

        # загружаем kv-файлы
        for kv in (
            'ui/main.kv', 'ui/add_note.kv', 'ui/archive.kv',
            'ui/weather.kv', 'ui/fish_calendar.kv'
        ):
            Builder.load_file(str(self.app_dir / kv))

        return RootLayout()                           # <-- меняем возвращаемый корень


if __name__ == '__main__':
    FishingDiaryApp().run()