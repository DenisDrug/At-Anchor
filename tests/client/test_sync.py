import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

# requests нужен клиенту, но не тестам: подставляем заглушку, если его нет.
try:
    import requests  # noqa: F401
except ImportError:
    stub = types.ModuleType("requests")

    class RequestException(Exception):
        pass

    stub.RequestException = RequestException
    stub.request = lambda *args, **kwargs: None
    sys.modules["requests"] = stub

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import utils.db as db  # noqa: E402
import utils.preferences as preferences  # noqa: E402
import utils.sync as sync  # noqa: E402
import utils.accounts as accounts  # noqa: E402


class SyncTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data_dir = Path(self.tmp.name)

        patches = [
            mock.patch.object(db, "user_data_dir", return_value=self.data_dir),
            mock.patch.object(preferences, "user_data_dir", return_value=self.data_dir),
            mock.patch.object(preferences, "DEFAULT_BACKEND_URL", ""),
            mock.patch.dict(os.environ, {}, clear=False),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

        os.environ.pop("DIARY_API_URL", None)
        os.environ.pop("DIARY_API_TOKEN", None)
        db.init_db()

    def test_backend_settings_are_private(self):
        preferences.save_backend("http://example.test:8000/", "secret")

        self.assertEqual(preferences.backend_url(), "http://example.test:8000")
        self.assertEqual(preferences.backend_token(), "secret")

        mode = (self.data_dir / "backend.json").stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)

        preferences.save_backend("", "")
        self.assertEqual(preferences.backend_url(), "")

    def test_build_default_backend_is_used_last(self):
        with mock.patch.object(
            preferences, "DEFAULT_BACKEND_URL", "https://api.example.com/"
        ):
            self.assertEqual(
                preferences.backend_url(), "https://api.example.com"
            )

            preferences.save_backend("http://192.168.1.10:8010")
            self.assertEqual(
                preferences.backend_url(), "http://192.168.1.10:8010"
            )

            os.environ["DIARY_API_URL"] = "http://127.0.0.1:8010/"
            self.assertEqual(
                preferences.backend_url(), "http://127.0.0.1:8010"
            )

    def test_sync_pushes_pending_and_applies_server_notes(self):
        first = db.add_note(date="2026-12-01", time="07:30", location="Сенеж")
        db.add_note(date="2026-12-02", time="08:00", location="Сестра")
        self.assertEqual(len(db.pending_notes()), 2)
        preferences.save_backend("http://example.test:8000")

        sent = {}

        def fake_sync(notes):
            sent["notes"] = notes
            return {
                "accepted": [note["client_id"] for note in notes],
                "notes": [
                    {
                        "client_id": first,
                        "date": "2026-12-01",
                        "time": "07:30",
                        "location": "Сенеж (сервер)",
                        "tackle": "",
                        "bait": "Червь",
                        "groundbait": "",
                        "description": "",
                        "fish": "Окунь",
                        "fish_count": 3,
                        "weight_kg": 1.25,
                        "photo": "",
                        "video": "",
                        "weather": {"weather": [{"description": "ясно"}]},
                        "created_at": "2026-12-01T07:30:00+00:00",
                    }
                ],
            }

        with mock.patch.object(sync.api, "sync_notes", side_effect=fake_sync):
            result = sync.sync_notes()

        self.assertEqual(result, {"pushed": 2, "pulled": 1})
        self.assertEqual(len(sent["notes"]), 2)
        self.assertEqual(db.pending_notes(), [])

        note = db.get_note_by_date("2026-12-01")[0]
        self.assertEqual(note["location"], "Сенеж (сервер)")
        self.assertEqual(note["bait"], "Червь")
        self.assertEqual(note["fish"], "Окунь")
        self.assertEqual(note["fish_count"], 3)
        self.assertEqual(note["weight_kg"], 1.25)
        self.assertIsNotNone(note["weather_json"])

        payload = sent["notes"][0]
        self.assertEqual(payload["fish"], "")
        self.assertEqual(payload["fish_count"], 0)
        self.assertEqual(payload["weight_kg"], 0.0)

    def test_sync_without_server_is_reported(self):
        with self.assertRaises(sync.SyncError):
            sync.sync_notes()

    def test_auth_persists_only_session_token_and_logout_keeps_offline_notes(self):
        preferences.save_backend("http://example.test:8000")
        with mock.patch.object(accounts.api, "register", return_value={"token": "session-token", "name": "Тест", "email": "a@example.test"}):
            accounts.register("Тест", "a@example.test", "password123", "password123")
        saved = (self.data_dir / "backend.json").read_text(encoding="utf-8")
        self.assertIn("session-token", saved)
        self.assertNotIn("password123", saved)
        note_id = db.add_note(date="2026-12-01", time="08:00")
        with mock.patch.object(accounts.api, "logout"):
            accounts.logout()
        self.assertEqual(preferences.backend_token(), "")
        self.assertEqual(preferences.backend_url(), "http://example.test:8000")
        self.assertEqual(db.pending_notes()[0]["client_id"], note_id)

    def test_deleted_note_is_hidden_then_removed_after_sync(self):
        client_id = db.add_note(date="2026-12-04", time="09:00", location="Сенеж")
        db.mark_synced([client_id])
        preferences.save_backend("http://example.test:8000")

        db.delete_note(client_id)
        self.assertEqual(db.get_note_by_date("2026-12-04"), [])
        self.assertEqual(db.recent_notes(), [])
        self.assertEqual(db.note_count(), 0)
        self.assertEqual(db.locations(), [])

        sent = {}

        def fake_sync(notes):
            sent["notes"] = notes
            return {"accepted": [note["client_id"] for note in notes], "notes": []}

        with mock.patch.object(sync.api, "sync_notes", side_effect=fake_sync):
            sync.sync_notes()

        self.assertTrue(sent["notes"][0]["deleted"])
        self.assertEqual(db.pending_notes(), [])
        self.assertEqual(db.note_count(), 0)

    def test_server_tombstone_removes_local_note(self):
        client_id = db.add_note(date="2026-12-05", time="10:00")
        db.mark_synced([client_id])
        preferences.save_backend("http://example.test:8000")

        with mock.patch.object(
            sync.api,
            "sync_notes",
            return_value={
                "accepted": [],
                "notes": [{"client_id": client_id, "date": "2026-12-05", "deleted": True}],
            },
        ):
            sync.sync_notes()

        self.assertEqual(db.get_note_by_date("2026-12-05"), [])

    def test_local_note_is_pending_and_has_client_id(self):
        client_id = db.add_note(date="2026-12-03", time="06:00")
        self.assertTrue(client_id)

        pending = db.pending_notes()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["client_id"], client_id)
        self.assertEqual(pending[0]["synced"], 0)


if __name__ == "__main__":
    unittest.main()
