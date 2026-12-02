# main.py
from pathlib import Path

from kivy.lang import Builder
from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout  # noqa: F401 (регистрация)
from kivymd.uix.fitimage import FitImage  # noqa: F401 (регистрация)
from kivymd.uix.label import MDIcon  # noqa: F401 (регистрация)
from kivymd.uix.navigationdrawer import MDNavigationLayout  # noqa: F401
from kivymd.uix.selectioncontrol import MDSwitch  # noqa: F401 (регистрация)
from kivymd.uix.toolbar import MDTopAppBar  # noqa: F401 (регистрация)

from utils.db import init_db
from utils.preferences import dark_theme_enabled

# Обязательно импортируем классы экранов,
# чтобы парсер .kv их «узнал»
from screens.add_note import AddNoteScreen
from screens.archive import ArchiveScreen
from screens.weather import WeatherScreen
from screens.fish_calendar import FishCalendarScreen
from screens.settings import SettingsScreen


class RootLayout(MDNavigationLayout):
    """Корень приложения: ScreenManager + выдвижная панель навигации."""

    def toggle_nav_drawer(self) -> None:
        self.ids.nav_drawer.set_state("toggle")


class FishingDiaryApp(MDApp):
    def build(self):
        self.title = 'На Якоре'
        self.app_dir = Path(__file__).parent.resolve()
        init_db()
        self.theme_cls.primary_palette = 'Blue'
        self.theme_cls.theme_style = (
            'Dark' if dark_theme_enabled() else 'Light'
        )

        # загружаем kv-файлы
        for kv in (
            'ui/main.kv', 'ui/add_note.kv', 'ui/archive.kv',
            'ui/weather.kv', 'ui/fish_calendar.kv', 'ui/settings.kv'
        ):
            Builder.load_file(str(self.app_dir / kv))

        return RootLayout()                           # <-- меняем возвращаемый корень


if __name__ == '__main__':
    FishingDiaryApp().run()