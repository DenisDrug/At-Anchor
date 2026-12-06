"""Тесты определения места: GPS, разрешения Android и запасные варианты.

Kivy нужен для импорта модуля; таймеры и переход в главный поток подменяются,
чтобы тесты не зависели от цикла Clock.
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import utils.location as location  # noqa: E402
import utils.preferences as preferences  # noqa: E402


class FakeGps:
    def __init__(self):
        self.starts = 0
        self.stopped = False

    @property
    def started(self):
        return self.starts > 0

    def configure(self, on_location, on_status):
        self.on_location = on_location
        self.on_status = on_status

    def start(self, minTime, minDistance):
        self.starts += 1

    def stop(self):
        self.stopped = True


class LocationTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.schedule_once = mock.Mock(return_value=mock.Mock())
        self.schedule_interval = mock.Mock(return_value=mock.Mock())
        for patcher in (
            mock.patch.object(
                preferences, "user_data_dir", return_value=Path(self.tmp.name)
            ),
            mock.patch.object(location.Clock, "schedule_once", self.schedule_once),
            mock.patch.object(location.Clock, "schedule_interval", self.schedule_interval),
            mock.patch.object(
                location, "_deliver", side_effect=lambda func, *args: func(*args)
            ),
            mock.patch.object(location, "platform", "android"),
            mock.patch.object(location, "_last_known_fix", return_value=None),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        location._shutdown()
        self.addCleanup(location._shutdown)

        self.results = []

    def on_done(self, place, note=""):
        self.results.append((place, note))

    def locate_with(self, gps, platform="android", missing=()):
        with (
            mock.patch.object(location, "get_gps", return_value=gps),
            mock.patch.object(location, "platform", platform),
            mock.patch.object(
                location, "_missing_permissions", return_value=list(missing)
            ),
        ):
            location.locate(self.on_done)

    def test_desktop_without_saved_place_uses_fallback(self):
        with (
            mock.patch.object(location, "get_gps", return_value=None),
            mock.patch.object(location, "platform", "macosx"),
        ):
            location.locate(self.on_done)

        place, note = self.results[0]
        self.assertEqual(place, location.DESKTOP_FALLBACK)
        self.assertIn("резервные", note)

    def test_desktop_prefers_saved_place(self):
        preferences.save_last_place(53.5, 27.5)
        with (
            mock.patch.object(location, "get_gps", return_value=None),
            mock.patch.object(location, "platform", "macosx"),
        ):
            location.locate(self.on_done)

        self.assertEqual(self.results[0][0], (53.5, 27.5))

    def test_phone_without_gps_reports_reason(self):
        with (
            mock.patch.object(location, "get_gps", return_value=None),
            mock.patch.object(location, "platform", "android"),
        ):
            location.locate(self.on_done)

        self.assertEqual(self.results, [(None, "GPS доступен только на телефоне")])

    def test_missing_permission_is_requested_before_gps_starts(self):
        gps = FakeGps()
        with (
            mock.patch.object(location, "get_gps", return_value=gps),
            mock.patch.object(location, "platform", "android"),
            mock.patch.object(
                location, "_missing_permissions", return_value=["ACCESS_FINE_LOCATION"]
            ),
            mock.patch.object(location, "_request_permissions") as request,
        ):
            location.locate(self.on_done)

        request.assert_called_once()
        self.assertFalse(gps.started)

    def test_permission_wait_has_deadline(self):
        gps = FakeGps()
        with (
            mock.patch.object(location, "get_gps", return_value=gps),
            mock.patch.object(
                location, "_missing_permissions", return_value=["ACCESS_FINE_LOCATION"]
            ),
            mock.patch.object(location, "_request_permissions"),
        ):
            location.locate(self.on_done)

        self.schedule_once.assert_any_call(mock.ANY, location.PERMISSION_TIMEOUT)
        self.assertFalse(gps.started)

    def test_poll_starts_gps_when_permission_is_granted_without_callback(self):
        gps = FakeGps()
        with (
            mock.patch.object(location, "get_gps", return_value=gps),
            mock.patch.object(
                location, "_missing_permissions", return_value=["ACCESS_FINE_LOCATION"]
            ),
            mock.patch.object(location, "_request_permissions"),
        ):
            location.locate(self.on_done)

        with mock.patch.object(location, "_missing_permissions", return_value=[]):
            keep_polling = location._check_permissions(location._session, gps, self.on_done)

        self.assertTrue(gps.started)
        self.assertFalse(keep_polling)

    def test_gps_starts_once_when_callback_and_poll_both_fire(self):
        gps = FakeGps()
        with (
            mock.patch.object(location, "get_gps", return_value=gps),
            mock.patch.object(
                location, "_missing_permissions", return_value=["ACCESS_FINE_LOCATION"]
            ),
            mock.patch.object(location, "_request_permissions"),
        ):
            location.locate(self.on_done)
        session = location._session

        location._permissions_answered(session, gps, [True], self.on_done)
        with mock.patch.object(location, "_missing_permissions", return_value=[]):
            location._check_permissions(session, gps, self.on_done)

        self.assertEqual(gps.starts, 1)

    def test_fix_is_saved_and_reported(self):
        gps = FakeGps()
        self.locate_with(gps)
        self.assertTrue(gps.started)

        gps.on_location(lat=53.9, lon=25.2)

        self.assertEqual(self.results, [((53.9, 25.2), "")])
        self.assertEqual(preferences.last_place(), (53.9, 25.2))
        self.assertTrue(gps.stopped)

    def test_stale_fix_from_previous_request_is_ignored(self):
        first_gps = FakeGps()
        self.locate_with(first_gps)
        stale_on_location = first_gps.on_location

        second_gps = FakeGps()
        self.locate_with(second_gps)
        stale_on_location(lat=1.0, lon=2.0)

        self.assertEqual(self.results, [])
        self.assertIsNone(preferences.last_place())

    def test_timeout_falls_back_to_saved_place(self):
        preferences.save_last_place(53.5, 27.5)
        self.locate_with(FakeGps())

        location._timed_out(location._session, self.on_done)

        place, note = self.results[-1]
        self.assertEqual(place, (53.5, 27.5))
        self.assertIn("последнее известное место", note)

    def test_gps_timeout_without_saved_place_reports_none(self):
        self.locate_with(FakeGps())

        location._gps_timed_out(location._session, self.on_done)

        self.assertEqual(self.results[-1], (None, "GPS не нашёл место"))

    def test_gps_timeout_uses_fresh_last_known_fix(self):
        self.locate_with(FakeGps())

        with mock.patch.object(location, "_last_known_fix", return_value=(53.1, 27.1)):
            location._gps_timed_out(location._session, self.on_done)

        self.assertEqual(self.results[-1][0], (53.1, 27.1))
        self.assertIn("последняя известная точка", self.results[-1][1])
        self.assertEqual(preferences.last_place_source(), "gps")

    def test_chosen_place_skips_gps(self):
        preferences.save_last_place(53.5, 27.5, "Минск", source="search")
        gps = FakeGps()
        self.locate_with(gps)

        with mock.patch.object(location, "_missing_permissions", return_value=[]):
            location.locate(self.on_done)

        self.assertEqual(self.results[-1], ((53.5, 27.5), ""))
        self.assertEqual(gps.starts, 0)

    def test_locate_gps_ignores_chosen_place(self):
        preferences.save_last_place(53.5, 27.5, "Минск", source="search")
        gps = FakeGps()
        with (
            mock.patch.object(location, "get_gps", return_value=gps),
            mock.patch.object(location, "_missing_permissions", return_value=[]),
        ):
            location.locate_gps(self.on_done)

        self.assertEqual(gps.starts, 1)

    def test_denied_permission_reports_reason(self):
        gps = FakeGps()
        with mock.patch.object(location, "platform", "android"):
            location._permissions_answered(location._session, gps, [False], self.on_done)

        place, note = self.results[-1]
        self.assertIsNone(place)
        self.assertIn("разрешите", note)
        self.assertFalse(gps.started)

    def test_lookup_name_saves_nearest_city_for_stored_place(self):
        preferences.save_last_place(53.9, 25.2)
        with mock.patch.object(location, "current_weather", return_value={"name": "Лида"}):
            name = location._lookup_name((53.9, 25.2))

        self.assertEqual(name, "Лида")
        self.assertEqual(preferences.last_place_name(), "Лида")

    def test_lookup_name_does_not_store_name_for_other_place(self):
        preferences.save_last_place(10.0, 10.0)
        with mock.patch.object(location, "current_weather", return_value={"name": "Лида"}):
            name = location._lookup_name((53.9, 25.2))

        self.assertEqual(name, "Лида")
        self.assertEqual(preferences.last_place_name(), "")

    def test_lookup_name_failure_returns_empty(self):
        preferences.save_last_place(53.9, 25.2)
        with mock.patch.object(
            location, "current_weather", side_effect=RuntimeError("offline")
        ):
            self.assertEqual(location._lookup_name((53.9, 25.2)), "")

        self.assertEqual(preferences.last_place_name(), "")

    def test_new_fix_clears_name_of_previous_place(self):
        preferences.save_last_place(10.0, 10.0)
        preferences.save_place_name(10.0, 10.0, "Минск")
        gps = FakeGps()
        self.locate_with(gps)

        gps.on_location(lat=53.9, lon=25.2)

        self.assertEqual(preferences.last_place(), (53.9, 25.2))
        self.assertEqual(preferences.last_place_name(), "")

    def test_provider_disabled_reports_reason(self):
        self.locate_with(FakeGps())

        location._on_status(location._session, self.on_done, "provider-disabled")

        place, note = self.results[-1]
        self.assertIsNone(place)
        self.assertIn("выключена", note)


if __name__ == "__main__":
    unittest.main()
