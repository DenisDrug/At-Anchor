import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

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
import utils.sync_runner as runner  # noqa: E402


class ImmediateThread:
    """Запускает target синхронно, чтобы тест не зависел от планировщика."""

    def __init__(self, target, **kwargs):
        self.target = target

    def start(self):
        self.target()


class AutoSyncTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data_dir = Path(self.tmp.name)

        for patcher in (
            mock.patch.object(db, "user_data_dir", return_value=self.data_dir),
            mock.patch.object(preferences, "user_data_dir", return_value=self.data_dir),
            mock.patch.object(preferences, "DEFAULT_BACKEND_URL", ""),
            mock.patch.dict(os.environ, {}, clear=False),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

        os.environ.pop("DIARY_API_URL", None)
        os.environ.pop("DIARY_API_TOKEN", None)
        db.init_db()

        self.clock = mock.patch.object(
            runner.Clock,
            "schedule_once",
            side_effect=lambda callback, timeout=0: callback(0),
        )
        self.clock.start()
        self.addCleanup(self.clock.stop)

        self.thread = mock.patch.object(runner.threading, "Thread", ImmediateThread)
        self.thread.start()
        self.addCleanup(self.thread.stop)

    def test_auto_sync_setting_is_private_and_persisted(self):
        self.assertTrue(preferences.auto_sync_enabled())
        preferences.save_auto_sync(False)
        self.assertFalse(preferences.auto_sync_enabled())

        path = self.data_dir / "client.json"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_sync_is_skipped_without_server(self):
        with mock.patch.object(runner, "sync_notes") as fake:
            self.assertFalse(runner.sync_async())
            self.assertFalse(runner.auto_sync_after_save())
        fake.assert_not_called()

    def test_auto_flag_is_respected_but_manual_sync_still_works(self):
        preferences.save_backend("http://example.test:8010")
        preferences.save_auto_sync(False)

        with mock.patch.object(runner, "sync_notes", return_value={"pushed": 0, "pulled": 0}):
            self.assertFalse(runner.auto_sync_after_save())
            self.assertTrue(runner.sync_async())

    def test_callback_gets_error_and_lock_is_released(self):
        preferences.save_backend("http://example.test:8010")
        received = {}

        def fake_sync():
            raise OSError("network down")

        with mock.patch.object(runner, "sync_notes", side_effect=fake_sync):
            self.assertTrue(
                runner.sync_async(callback=lambda error, result: received.update(error=error))
            )

        self.assertIsInstance(received["error"], OSError)
        self.assertFalse(runner._lock.locked())

    def test_after_save_starts_sync_when_enabled(self):
        preferences.save_backend("http://example.test:8010")
        with mock.patch.object(
            runner, "sync_notes", return_value={"pushed": 1, "pulled": 1}
        ) as fake:
            self.assertTrue(runner.auto_sync_after_save())
        fake.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
