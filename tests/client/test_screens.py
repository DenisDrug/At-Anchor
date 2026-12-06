"""Тесты экранов: KV-правила, навигация и пользовательские действия.

Kivy/KivyMD требуют окна; в CI тесты запускаются под xvfb-run.
"""

import base64
import importlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from kivy.app import App  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.lang import Builder  # noqa: E402
from kivymd.app import MDApp  # noqa: E402

import utils.db as db  # noqa: E402
import utils.preferences as preferences  # noqa: E402
import utils.location as location  # noqa: E402
from utils.theme import palette  # noqa: E402
from ui.components import GuestAccountButton  # noqa: E402

add_note_screen = importlib.import_module("screens.add_note")
archive_screen = importlib.import_module("screens.archive")
locations_screen = importlib.import_module("screens.locations")
settings_screen = importlib.import_module("screens.settings")
units_screen = importlib.import_module("screens.units")
notifications_screen = importlib.import_module("screens.notifications")
sun_moon_screen = importlib.import_module("screens.sun_moon")
weather_screen = importlib.import_module("screens.weather")

KV_FILES = (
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
)


class ScreenTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import main  # регистрирует KivyMD-виджеты в Kivy Factory

        for kv in KV_FILES:
            Builder.load_file(str(ROOT / kv))

        # Kivy не разрешает повторно применять один и тот же class rule к
        # нескольким живым деревьям, поэтому корень создаётся один раз.
        cls.app = MDApp()
        cls.app.palette = palette
        cls.running_app = mock.patch.object(
            App, "get_running_app", return_value=cls.app
        )
        cls.running_app.start()
        cls.root = main.RootLayout()
        cls.screens = cls.root.ids.scr_mngr

    @classmethod
    def tearDownClass(cls):
        cls.running_app.stop()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        data_dir = Path(self.tmp.name)

        for patcher in (
            mock.patch.object(db, "user_data_dir", return_value=data_dir),
            mock.patch.object(preferences, "user_data_dir", return_value=data_dir),
            mock.patch.object(preferences, "DEFAULT_BACKEND_URL", ""),
            mock.patch.dict(os.environ, {}, clear=False),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

        os.environ.pop("DIARY_API_URL", None)
        os.environ.pop("DIARY_API_TOKEN", None)
        db.init_db()

        for module in (
            add_note_screen,
            archive_screen,
            locations_screen,
            settings_screen,
            units_screen,
            notifications_screen,
            sun_moon_screen,
            weather_screen,
        ):
            patcher = mock.patch.object(module, "toast")
            patcher.start()
            self.addCleanup(patcher.stop)

        self.screens.current = "add"
        add = self.screens.get_screen("add")
        for key in (
            "loc",
            "tack",
            "bt",
            "gr",
            "ds",
            "fish",
            "fish_count",
            "length",
            "weight",
        ):
            add.ids[key].text = ""

    def test_root_has_all_screens_and_navigation_drawer(self):
        self.assertEqual(
            set(self.screens.screen_names),
            {
                "add",
                "archive",
                "locations",
                "weather",
                "fishcal",
                "settings",
                "units",
                "notifications",
                "login",
                "register",
                "reset_password",
                "sun_moon",
            },
        )
        self.assertIn("nav_drawer", self.root.ids)

        drawer = self.root.ids.nav_drawer
        with mock.patch.object(drawer, "set_state") as set_state:
            self.root.toggle_nav_drawer()
        set_state.assert_called_once_with("toggle", animation=False)

    def test_start_view_opens_drawer_on_catches_not_add_form(self):
        with mock.patch.object(location, "locate"):
            with mock.patch("utils.accounts.current_user", return_value={"name": "Denis", "email": "d@x.ru"}):
                self.root.refresh_account()
                self.root.open_start_view()
            self.assertEqual(self.screens.current, "archive")
            self.assertEqual(self.root.ids.nav_drawer.state, "open")

            self.root.ids.nav_drawer.set_state("close", animation=False)
            with mock.patch("utils.accounts.current_user", return_value=None):
                self.root.refresh_account()
                self.root.open_start_view()
            self.assertEqual(self.screens.current, "weather")
        self.root.ids.nav_drawer.set_state("close", animation=False)

    def test_add_note_saves_catch_and_starts_auto_sync(self):
        add = self.screens.get_screen("add")
        add.ids.loc.text = "Сенеж"
        add.ids.fish.text = "Щука"
        add.ids.fish_count.text = "2"
        add.ids.length.text = "45"
        add.ids.weight.text = "3,75"

        with (
            mock.patch.object(add_note_screen, "add_note", return_value="cid") as save,
            mock.patch.object(
                add_note_screen, "auto_sync_after_save", return_value=True
            ) as auto_sync,
        ):
            add.save()

        save.assert_called_once()
        fields = save.call_args.kwargs
        self.assertEqual(fields["fish"], "Щука")
        self.assertEqual(fields["fish_count"], 2)
        self.assertEqual(fields["length_cm"], 45.0)
        self.assertEqual(fields["weight_kg"], 3.75)
        auto_sync.assert_called_once_with()
        self.assertEqual(self.screens.current, "archive")

    def test_add_note_rejects_invalid_catch_values(self):
        add = self.screens.get_screen("add")
        add.ids.fish_count.text = "много"

        with mock.patch.object(add_note_screen, "add_note") as save:
            add.save()

        save.assert_not_called()
        self.assertEqual(self.screens.current, "add")

    def test_archive_displays_catch_fields(self):
        db.add_note(
            date="2026-12-01",
            time="07:30",
            location="Сенеж",
            fish="Щука",
            fish_count=2,
            length_cm=45,
            weight_kg=3.75,
        )
        archive = self.screens.get_screen("archive")
        archive.show_note("2026-12-01")

        card = archive.ids.notes.children[0]
        self.assertEqual(card.fish, "Щука")
        self.assertIn("2 шт.", card.meta)
        self.assertIn("0.45 м", card.meta)
        self.assertIn("3.75 кг", card.meta)
        self.assertEqual(card.location, "Сенеж")

    def test_locations_groups_catches_and_opens_archive(self):
        db.add_note(
            date="2026-11-30",
            time="07:30",
            location="Сенеж",
            fish="Щука",
            fish_count=2,
        )
        db.add_note(
            date="2026-12-02",
            time="08:00",
            location="Сенеж",
            fish="Окунь",
            fish_count=3,
        )
        db.add_note(
            date="2026-12-01",
            time="09:00",
            location="Сестра",
            fish="Лещ",
            fish_count=1,
        )

        locations = self.screens.get_screen("locations")
        locations.on_pre_enter()

        self.assertEqual(locations.ids.summary.text, "Места · 2")
        cards = {card.name: card for card in locations.ids.locations_list.children}
        self.assertEqual(set(cards), {"Сенеж", "Сестра"})
        self.assertEqual(cards["Сенеж"].meta, "2 записи · 5 рыб")
        self.assertIn("02.12.2026", cards["Сенеж"].last)
        self.assertEqual(cards["Сестра"].meta, "1 запись · 1 рыба")

        locations.open_location("Сенеж")
        self.assertEqual(self.screens.current, "archive")
        archive = self.screens.get_screen("archive")
        self.assertEqual(archive.ids.summary.text, "Сенеж")
        self.assertEqual(len(archive.ids.notes.children), 2)

    def test_locations_shows_empty_state(self):
        locations = self.screens.get_screen("locations")
        locations.on_pre_enter()

        self.assertEqual(locations.ids.summary.text, "Локации")
        self.assertEqual(locations.ids.empty.opacity, 1)
        self.assertEqual(len(locations.ids.locations_list.children), 0)

    def test_settings_has_no_technical_controls(self):
        settings = self.screens.get_screen("settings")
        for key in (
            "key_input",
            "server_input",
            "token_input",
            "sync_status",
            "auto_sync",
        ):
            self.assertNotIn(key, settings.ids)

    def test_settings_toggles_theme(self):
        settings = self.screens.get_screen("settings")

        settings.toggle_theme(True)
        self.assertTrue(preferences.dark_theme_enabled())
        self.assertEqual(self.app.theme_cls.theme_style, "Dark")

        settings.toggle_theme(False)
        self.assertFalse(preferences.dark_theme_enabled())
        self.assertEqual(self.app.theme_cls.theme_style, "Light")

    def test_settings_links_to_units_and_notifications(self):
        settings = self.screens.get_screen("settings")

        settings.go_units()
        self.assertEqual(self.screens.current, "units")

        settings.go_notifications()
        self.assertEqual(self.screens.current, "notifications")

    def test_guest_sidebar_login_button_survives_repeated_taps(self):
        button = next(
            widget
            for widget in self.root.walk()
            if isinstance(widget, GuestAccountButton)
            and getattr(widget.action, "__self__", None) is self.root
        )
        self.root.guest = True

        with mock.patch.object(self.root, "close_nav_drawer"):
            for _ in range(2):
                self.screens.current = "weather"
                button.trigger_action(duration=0)
                self.assertEqual(self.screens.current, "login")
                self.assertIsNotNone(button.action)

    def test_guest_settings_login_button_survives_repeated_taps(self):
        settings = self.screens.get_screen("settings")
        button = next(
            widget
            for widget in settings.walk()
            if isinstance(widget, GuestAccountButton)
        )
        settings.guest = True

        for _ in range(2):
            self.screens.current = "settings"
            button.trigger_action(duration=0)
            self.assertEqual(self.screens.current, "login")
            self.assertIsNotNone(button.action)

    def test_logged_in_settings_menu_button_is_not_covered(self):
        self.root.size = (360, 740)
        settings = self.screens.get_screen("settings")
        with mock.patch(
            "utils.accounts.current_user",
            return_value={"name": "Denis", "email": "denis@example.com"},
        ):
            self.screens.current = "settings"
        self.assertFalse(settings.guest)
        for _ in range(3):
            Clock.tick()

        burger = next(
            widget
            for widget in settings.walk()
            if type(widget).__name__ == "MDIconButton" and widget.icon == "menu"
        )
        x, y = burger.to_window(*burger.center)
        blockers = [
            widget
            for widget in self.root.walk(restrict=False)
            if widget.disabled and widget.collide_point(x, y)
        ]
        self.assertEqual(blockers, [])

    def test_units_screen_changes_preference(self):
        units = self.screens.get_screen("units")
        units.choose("temperature", "f")

        self.assertEqual(preferences.units()["temperature"], "f")
        self.assertEqual(units.ids.value_temperature.value, "Фаренгейт (°F)")

    def test_notifications_screen_saves_schedule(self):
        notifications = self.screens.get_screen("notifications")

        notifications.choose_days(3)
        notifications.toggle("sound", False)

        saved = preferences.notifications()
        self.assertEqual(saved["days_before"], 3)
        self.assertFalse(saved["sound"])

    def test_entering_settings_does_not_rewrite_theme(self):
        settings = self.screens.get_screen("settings")
        settings.ids.dark_theme.active = True
        preferences.save_dark_theme(False)

        with mock.patch.object(
            settings_screen.preferences, "save_dark_theme"
        ) as save:
            settings.on_pre_enter()
        save.assert_not_called()

    def test_sun_moon_uses_last_known_place(self):
        preferences.save_last_place(53.5, 27.5)
        sun = self.screens.get_screen("sun_moon")

        with (
            mock.patch.object(location, "locate") as locate,
            mock.patch.object(location, "resolve_name") as resolve,
        ):
            sun.on_pre_enter()

        self.assertEqual(sun.city, "53,50; 27,50")
        locate.assert_called_once()
        resolve.assert_called_once()

    def test_sun_moon_shows_city_name_for_saved_place(self):
        preferences.save_last_place(53.5, 27.5)
        preferences.save_place_name(53.5, 27.5, "Лида")
        sun = self.screens.get_screen("sun_moon")

        with (
            mock.patch.object(location, "locate"),
            mock.patch.object(location, "resolve_name") as resolve,
        ):
            sun.on_pre_enter()

        self.assertEqual(sun.city, "Лида")
        resolve.assert_not_called()

    def test_sun_moon_applies_name_only_for_current_place(self):
        preferences.save_last_place(53.5, 27.5)
        sun = self.screens.get_screen("sun_moon")
        with (
            mock.patch.object(location, "locate"),
            mock.patch.object(location, "resolve_name"),
        ):
            sun.on_pre_enter()

        sun._on_name((1.0, 2.0), "Минск")
        self.assertEqual(sun.city, "53,50; 27,50")

        sun._on_name((53.5, 27.5), "Лида")
        self.assertEqual(sun.city, "Лида")

    def test_sun_moon_reports_missing_place(self):
        sun = self.screens.get_screen("sun_moon")

        sun._on_place(None, "GPS доступен только на телефоне")

        self.assertEqual(sun.city, "Место не определено")

    def test_weather_reports_missing_place(self):
        weather = self.screens.get_screen("weather")

        weather._on_place(None, "Нет доступа к геолокации")

        self.assertEqual(weather.ids.city.text, "Место не определено")
        self.assertTrue(weather.ids.desc.text.startswith("Нет доступа к геолокации"))

    def test_weather_shows_found_places_and_loads_chosen_one(self):
        weather = self.screens.get_screen("weather")
        option = {"name": "Лида", "lat": 53.89, "lon": 25.3, "region": "Гродненская область, BY"}

        weather._show_places([option], "")
        self.assertEqual(len(weather.ids.results.children), 1)
        self.assertEqual(weather.ids.results_hint.text, "Выберите место:")

        with mock.patch.object(weather, "_load") as load:
            weather.choose_place(option)

        self.assertEqual(preferences.last_place(), (53.89, 25.3))
        self.assertEqual(preferences.last_place_source(), "search")
        self.assertEqual(preferences.last_place_name(), "Лида")
        self.assertEqual(weather._chosen_name, "Лида")
        load.assert_called_once_with(53.89, 25.3)

    def test_archive_add_button_opens_add_screen(self):
        archive = self.screens.get_screen("archive")
        self.screens.current = "archive"

        archive.add_catch()

        self.assertEqual(self.screens.current, "add")

    def test_archive_deletes_catch_and_refreshes_list(self):
        client_id = db.add_note(date="2026-12-06", time="11:00", location="Сенеж", fish="Окунь")
        archive = self.screens.get_screen("archive")
        archive.show_recent()
        self.assertEqual(len(archive.ids.notes.children), 1)
        dialog = mock.Mock()

        with mock.patch.object(archive_screen, "auto_sync_after_save") as auto_sync:
            archive._delete(client_id, dialog)

        dialog.dismiss.assert_called_once()
        auto_sync.assert_called_once_with()
        self.assertEqual(db.note_count(), 0)
        self.assertEqual(len(archive.ids.notes.children), 0)

    def test_settings_saves_and_clears_avatar(self):
        source = Path(self.tmp.name) / "avatar.png"
        source.write_bytes(
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0l"
                "EQVR42mP8/x8AAusB9Y9ZQmcAAAAASUVORK5CYII="
            )
        )

        settings = self.screens.get_screen("settings")
        settings._set_avatar([str(source)])

        saved = Path(preferences.avatar_path())
        self.assertTrue(saved.is_file())
        self.assertEqual(saved.parent, Path(self.tmp.name) / "media")
        self.assertEqual(settings.avatar_source, str(saved))
        self.assertEqual(settings.ids.avatar_status.text, "Аватар выбран")

        settings.clear_avatar()
        self.assertEqual(preferences.avatar_path(), "")
        self.assertEqual(settings.ids.avatar_status.text, "Аватар не выбран")


if __name__ == "__main__":
    unittest.main()
