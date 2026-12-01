"""Тесты экранов: KV-правила, навигация и пользовательские действия.

Kivy/KivyMD требуют окна; в CI тесты запускаются под xvfb-run.
"""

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
from kivy.lang import Builder  # noqa: E402
from kivymd.app import MDApp  # noqa: E402

import utils.db as db  # noqa: E402
import utils.preferences as preferences  # noqa: E402

add_note_screen = importlib.import_module("screens.add_note")
archive_screen = importlib.import_module("screens.archive")
settings_screen = importlib.import_module("screens.settings")

KV_FILES = (
    "ui/main.kv",
    "ui/add_note.kv",
    "ui/archive.kv",
    "ui/weather.kv",
    "ui/fish_calendar.kv",
    "ui/settings.kv",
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
            mock.patch.dict(os.environ, {}, clear=False),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

        os.environ.pop("DIARY_API_URL", None)
        os.environ.pop("DIARY_API_TOKEN", None)
        db.init_db()

        for module in (add_note_screen, archive_screen, settings_screen):
            patcher = mock.patch.object(module, "toast")
            patcher.start()
            self.addCleanup(patcher.stop)

        self.screens.current = "add"
        add = self.screens.get_screen("add")
        for key in ("loc", "tack", "bt", "gr", "ds", "fish", "fish_count", "weight"):
            add.ids[key].text = ""

    def test_root_has_all_screens_and_navigation_drawer(self):
        self.assertEqual(
            set(self.screens.screen_names),
            {"add", "archive", "weather", "fishcal", "settings"},
        )
        self.assertIn("nav_drawer", self.root.ids)

        drawer = self.root.ids.nav_drawer
        with mock.patch.object(drawer, "set_state") as set_state:
            self.root.toggle_nav_drawer()
        set_state.assert_called_once_with("toggle")

    def test_add_note_saves_catch_and_starts_auto_sync(self):
        add = self.screens.get_screen("add")
        add.ids.loc.text = "Сенеж"
        add.ids.fish.text = "Щука"
        add.ids.fish_count.text = "2"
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
            weight_kg=3.75,
        )
        archive = self.screens.get_screen("archive")
        archive.show_note("2026-12-01")

        text = archive.ids.note_label.text
        self.assertIn("Щука", text)
        self.assertIn("2 шт.", text)
        self.assertIn("3.75 кг", text)

    def test_settings_toggle_and_manual_sync(self):
        settings = self.screens.get_screen("settings")

        settings.toggle_auto_sync(False)
        self.assertFalse(preferences.auto_sync_enabled())
        preferences.save_backend("http://example.test:8010")

        with mock.patch.object(settings_screen, "sync_async", return_value=True) as sync:
            settings.sync_now()

        sync.assert_called_once()
        self.assertEqual(settings.ids.sync_status.text, "Синхронизация…")

    def test_entering_settings_does_not_rewrite_auto_sync(self):
        settings = self.screens.get_screen("settings")
        with mock.patch.object(settings_screen, "save_auto_sync") as save:
            settings.on_pre_enter()
        save.assert_not_called()

    def test_settings_reports_sync_result(self):
        settings = self.screens.get_screen("settings")
        settings._sync_finished(None, {"pushed": 1, "pulled": 2})
        self.assertIn("Отправлено: 1", settings.ids.sync_status.text)


if __name__ == "__main__":
    unittest.main()
