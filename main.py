# main.py
from pathlib import Path

from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.logger import Logger
from kivy.properties import BooleanProperty, StringProperty
from kivy.uix.screenmanager import NoTransition
from kivymd.app import MDApp
from kivymd.toast import toast
from kivymd.uix.boxlayout import MDBoxLayout  # noqa: F401 (регистрация)
from kivymd.uix.button import MDFlatButton
from kivymd.uix.dialog import MDDialog
from kivymd.uix.fitimage import FitImage  # noqa: F401 (регистрация)
from kivymd.uix.label import MDIcon  # noqa: F401 (регистрация)
from kivymd.uix.navigationdrawer import MDNavigationLayout  # noqa: F401
from kivymd.uix.selectioncontrol import MDSwitch  # noqa: F401 (регистрация)
from kivymd.uix.toolbar import MDTopAppBar  # noqa: F401 (регистрация)

from utils import accounts
from utils.db import init_db
from utils.preferences import dark_theme_enabled
from utils.reminders import notify_if_due
from utils.theme import palette
from ui.components import GuestAccountButton  # noqa: F401 (регистрация KV)

# Обязательно импортируем классы экранов,
# чтобы парсер .kv их «узнал»
from screens.add_note import AddNoteScreen
from screens.archive import ArchiveScreen
from screens.locations import LocationsScreen
from screens.weather import WeatherScreen
from screens.fish_calendar import FishCalendarScreen
from screens.settings import SettingsScreen
from screens.units import UnitsScreen
from screens.notifications import NotificationsScreen
from screens.login import LoginScreen
from screens.register import RegisterScreen
from screens.reset_password import ResetPasswordScreen
from screens.sun_moon import SunMoonScreen

APP_DIR = Path(__file__).parent.resolve()
FONT_DIR = APP_DIR / "assets" / "fonts"

for name, filename in (
    ("Manrope", "Manrope-Regular.ttf"),
    ("ManropeSemiBold", "Manrope-SemiBold.ttf"),
    ("ManropeExtraBold", "Manrope-ExtraBold.ttf"),
):
    path = FONT_DIR / filename
    if path.is_file():
        LabelBase.register(
            name=name,
            fn_regular=str(path),
            fn_bold=str(path),
        )


class RootLayout(MDNavigationLayout):
    """Корень приложения: ScreenManager + выдвижная панель навигации."""

    guest = BooleanProperty(True)
    account_name = StringProperty("")
    account_email = StringProperty("")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.refresh_account()

    def refresh_account(self) -> None:
        user = accounts.current_user()
        self.guest = user is None
        self.account_name = str(user["name"]) if user else ""
        self.account_email = str(user["email"]) if user else ""

    def open_start_view(self) -> None:
        """При запуске открываем рабочий экран и боковое меню, а не форму улова."""
        manager = self.ids.scr_mngr
        previous_transition = manager.transition
        try:
            manager.transition = NoTransition()
            manager.current = "weather" if self.guest else "archive"
        finally:
            manager.transition = previous_transition
        self.ids.nav_drawer.set_state("open", animation=False)

    def toggle_nav_drawer(self) -> None:
        # KivyMD swallows child taps while the drawer is opening. Open it
        # synchronously so its buttons work on the first tap.
        self.ids.nav_drawer.set_state("toggle", animation=False)

    def close_nav_drawer(self, animated: bool = True) -> None:
        self.ids.nav_drawer.set_state("close", animation=animated)

    def go(self, screen: str) -> None:
        manager = self.ids.scr_mngr
        if screen in manager.screen_names:
            manager.current = screen
        self.close_nav_drawer()

    def open_auth(self, source: str = "menu") -> None:
        """Route every guest/account entry point through one safe transition."""
        target = "login" if self.guest else "settings"
        current = self.ids.scr_mngr.current
        Logger.info(
            f"AuthNavigation: source={source}, current={current}, target={target}"
        )
        self._finish_auth_navigation(target)

    def _finish_auth_navigation(self, target: str) -> None:
        try:
            manager = self.ids.scr_mngr
            if not manager.has_screen(target):
                Logger.error(f"AuthNavigation: screen '{target}' is not registered")
                self.close_nav_drawer(animated=False)
                return
            previous_transition = manager.transition
            try:
                manager.transition = NoTransition()
                manager.current = target
            finally:
                manager.transition = previous_transition
            self.close_nav_drawer(animated=False)
            Logger.info(
                f"AuthNavigation: opened={manager.current}, "
                f"drawer={self.ids.nav_drawer.status}"
            )
        except Exception:
            Logger.exception("AuthNavigation: failed to open the auth screen")

    def guest_blocked(self) -> None:
        toast("Войдите или создайте аккаунт, чтобы продолжить")
        self.go("login")

    def logout(self) -> None:
        accounts.logout()
        self.refresh_account()
        toast("Вы вышли из аккаунта")
        self.go("settings")

    def show_about(self) -> None:
        dialog = MDDialog(
            title="На Якоре",
            text=(
                "Дневник рыбалки: заметки, уловы, погода и активность рыбы.\n\n"
                "Данные хранятся локально и синхронизируются с сервером."
            ),
            buttons=[
                MDFlatButton(
                    text="Закрыть",
                    on_release=lambda *_args: dialog.dismiss(),
                )
            ],
        )
        dialog.open()


class FishingDiaryApp(MDApp):
    def build(self):
        self.title = "На Якоре"
        self.app_dir = APP_DIR
        self.palette = palette
        init_db()

        self.theme_cls.primary_palette = "Amber"
        self.theme_cls.accent_palette = "Teal"
        self.set_theme(dark_theme_enabled())

        for kv in (
            "ui/components.kv",
            "ui/main.kv",
            "ui/add_note.kv",
            "ui/archive.kv",
            "ui/locations.kv",
            "ui/weather.kv",
            "ui/fish_calendar.kv",
            "ui/settings.kv",
            "ui/units.kv",
            "ui/notifications.kv",
            "ui/auth.kv",
            "ui/sun_moon.kv",
        ):
            Builder.load_file(str(self.app_dir / kv))

        return RootLayout()

    def set_theme(self, dark: bool) -> None:
        self.theme_cls.theme_style = "Dark" if dark else "Light"
        palette.apply(bool(dark))
        Window.clearcolor = palette.bg

    def on_start(self):
        self.root.open_start_view()
        Clock.schedule_once(self._check_reminders, 5)
        Clock.schedule_interval(self._check_reminders, 60)

    def _check_reminders(self, *_args):
        try:
            notify_if_due()
        except Exception:
            # Напоминания не должны ронять приложение.
            pass


if __name__ == "__main__":
    FishingDiaryApp().run()
