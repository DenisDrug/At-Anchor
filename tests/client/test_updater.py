"""Разбор релизов GitHub и отказ установки вне Android.

Загрузка через DownloadManager и установка через системный установщик
работают только на телефоне и проверяются вручную.
"""

import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import utils.updater as updater  # noqa: E402
from utils.version import VERSION_NAME  # noqa: E402


def release(tag="v1.1.0-12", assets=None, body="Новые рыбы"):
    if assets is None:
        assets = [
            {"name": "at-anchor-1.1.0.apk", "browser_download_url": "https://github.test/a.apk"},
        ]
    return {"tag_name": tag, "assets": assets, "body": body}


class NewerReleaseTestCase(unittest.TestCase):
    def test_newer_build_with_apk_is_offered(self):
        info = updater.newer_release(release(), installed_code=11)

        self.assertEqual(info.version_code, 12)
        self.assertEqual(info.version_name, "1.1.0")
        self.assertEqual(info.apk_url, "https://github.test/a.apk")
        self.assertEqual(info.notes, "Новые рыбы")

    def test_same_or_older_build_is_not_offered(self):
        self.assertIsNone(updater.newer_release(release(), installed_code=12))
        self.assertIsNone(updater.newer_release(release(), installed_code=13))

    def test_release_without_apk_is_ignored(self):
        self.assertIsNone(
            updater.newer_release(release(assets=[{"name": "notes.txt"}]), installed_code=1)
        )

    def test_tag_with_wrong_format_is_ignored(self):
        self.assertIsNone(updater.newer_release(release(tag="latest"), installed_code=1))
        self.assertIsNone(updater.newer_release(release(tag="v1.1.0"), installed_code=1))

    def test_empty_response_means_no_release(self):
        self.assertIsNone(updater.newer_release({}, installed_code=1))


class CheckUpdateTestCase(unittest.TestCase):
    def test_check_uses_latest_release_and_installed_code(self):
        with (
            mock.patch.object(updater, "fetch_latest_release", return_value=release()),
            mock.patch.object(updater, "installed_version_code", return_value=5),
        ):
            info = updater.check_update()

        self.assertEqual(info.version_code, 12)

    def test_network_error_is_raised_to_caller(self):
        with mock.patch.object(updater, "fetch_latest_release", side_effect=OSError("нет сети")):
            with self.assertRaises(OSError):
                updater.check_update()

    def test_version_code_is_read_only_on_android(self):
        with mock.patch.object(updater, "platform", "macosx"):
            with self.assertRaises(RuntimeError):
                updater.installed_version_code()

    def test_download_is_refused_outside_android(self):
        with mock.patch.object(updater, "platform", "macosx"):
            with self.assertRaises(RuntimeError):
                updater.start_download("https://github.test/a.apk")


class VersionConsistencyTestCase(unittest.TestCase):
    def test_buildozer_spec_matches_client_version_name(self):
        spec = (ROOT / "buildozer.spec").read_text(encoding="utf-8")
        name = re.search(r"^version\s*=\s*(\S+)", spec, re.M)

        self.assertIsNotNone(name)
        self.assertEqual(name.group(1), VERSION_NAME)


if __name__ == "__main__":
    unittest.main()
