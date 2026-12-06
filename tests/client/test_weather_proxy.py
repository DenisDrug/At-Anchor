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

import utils.api as api  # noqa: E402
import utils.preferences as preferences  # noqa: E402
import utils.weather_api as weather  # noqa: E402


class WeatherProxyTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.object(
            preferences, "user_data_dir", return_value=Path(self.tmp.name)
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        patcher = mock.patch.object(preferences, "DEFAULT_BACKEND_URL", "")
        patcher.start()
        self.addCleanup(patcher.stop)

        patcher = mock.patch.dict(os.environ, {}, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("DIARY_API_URL", None)
        os.environ.pop("DIARY_API_TOKEN", None)
        os.environ.pop("OWM_API_KEY", None)
        os.environ.pop("OWM_KEY_FILE", None)

    def test_uses_backend_when_configured(self):
        preferences.save_backend("http://example.test:8010", "secret")
        response = mock.Mock(status_code=200)
        response.json.return_value = {"name": "Лида", "main": {"temp": -4.4}}

        with mock.patch.object(api.requests, "request", return_value=response) as request:
            data = weather.current_weather(53.9, 25.2)

        self.assertEqual(data["name"], "Лида")
        method, url = request.call_args.args
        self.assertEqual(method, "GET")
        self.assertEqual(
            url,
            "http://example.test:8010/api/v1/weather?lat=53.9&lon=25.2&lang=ru&units=metric",
        )
        self.assertEqual(
            request.call_args.kwargs["headers"],
            {"Authorization": "Bearer secret"},
        )

    def test_uses_backend_for_forecast(self):
        preferences.save_backend("http://example.test:8010", "secret")
        response = mock.Mock(status_code=200)
        response.json.return_value = {"city": {"name": "Лида"}, "list": []}

        with mock.patch.object(api.requests, "request", return_value=response) as request:
            data = weather.forecast(53.9, 25.2, cnt=8)

        self.assertEqual(data["city"]["name"], "Лида")
        method, url = request.call_args.args
        self.assertEqual(method, "GET")
        self.assertEqual(
            url,
            "http://example.test:8010/api/v1/forecast"
            "?lat=53.9&lon=25.2&lang=ru&units=metric&cnt=8",
        )

    def test_uses_local_key_for_forecast_without_backend(self):
        preferences.save_backend("", "")
        response = mock.Mock()
        response.json.return_value = {"city": {"name": "Солигорск"}}

        with (
            mock.patch.object(weather, "_load_api_key", return_value="local-key"),
            mock.patch.object(weather.requests, "get", return_value=response) as get,
        ):
            data = weather.forecast(53.9, 25.2)

        self.assertEqual(data["city"]["name"], "Солигорск")
        self.assertEqual(get.call_args.kwargs["params"]["appid"], "local-key")
        self.assertEqual(get.call_args.kwargs["params"]["cnt"], 40)

    def test_uses_local_key_without_backend(self):
        preferences.save_backend("", "")
        response = mock.Mock()
        response.json.return_value = {"name": "Солигорск"}

        with (
            mock.patch.object(weather, "_load_api_key", return_value="local-key"),
            mock.patch.object(weather.requests, "get", return_value=response) as get,
        ):
            data = weather.current_weather(53.9, 25.2)

        self.assertEqual(data["name"], "Солигорск")
        self.assertEqual(get.call_args.kwargs["params"]["appid"], "local-key")

    def test_without_backend_and_key_weather_is_unavailable(self):
        preferences.save_backend("", "")
        with mock.patch.object(weather, "_load_api_key", return_value=None):
            self.assertFalse(weather.weather_configured())
            with self.assertRaises(RuntimeError):
                weather.current_weather(53.9, 25.2)

    def test_backend_error_is_reported(self):
        preferences.save_backend("http://example.test:8010")
        response = mock.Mock(status_code=503)
        response.json.return_value = {"detail": "Weather service is not configured"}

        with mock.patch.object(api.requests, "request", return_value=response):
            with self.assertRaises(api.ApiError) as raised:
                weather.current_weather(53.9, 25.2)

        self.assertIn("not configured", str(raised.exception))


class PlaceOptionsTestCase(unittest.TestCase):
    def test_prefers_russian_name_and_keeps_region(self):
        options = weather.place_options(
            [
                {
                    "name": "Lida",
                    "local_names": {"ru": "Лида"},
                    "lat": 53.89,
                    "lon": 25.3,
                    "state": "Гродненская область",
                    "country": "BY",
                },
                {"name": "Broken", "lat": "x", "lon": 1},
                "not a dict",
            ]
        )

        self.assertEqual(
            options,
            [
                {
                    "name": "Лида",
                    "lat": 53.89,
                    "lon": 25.3,
                    "region": "Гродненская область, BY",
                }
            ],
        )

    def test_non_list_response_gives_no_options(self):
        self.assertEqual(weather.place_options({"detail": "error"}), [])


if __name__ == "__main__":
    unittest.main()
