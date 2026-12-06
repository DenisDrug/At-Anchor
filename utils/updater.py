"""Проверка и установка новой версии приложения.

Последний релиз берётся из GitHub Releases (репозиторий публичный, токен не
нужен). APK скачивает системный DownloadManager, а установку подтверждает
пользователь в системном установщике. Android отклоняет APK, подписанный
другим ключом, поэтому релизы подписываются постоянным ключом из секретов CI.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

import requests
from kivy.clock import Clock
from kivy.utils import platform

LATEST_RELEASE_URL = "https://api.github.com/repos/DenisDrug/At-Anchor/releases/latest"
APK_NAME = "at-anchor-update.apk"
POLL_SECONDS = 1.0
REQUEST_TIMEOUT = 15
_APK_MIME = "application/vnd.android.package-archive"
# Тег релиза: v<версия>-<код сборки>, например v1.0.0-12.
_TAG_RE = re.compile(r"^v(?P<name>\d+(?:\.\d+)*)-(?P<code>\d+)$")


@dataclass(frozen=True)
class UpdateInfo:
    version_code: int
    version_name: str
    apk_url: str
    notes: str


def installed_version_code() -> int:
    """versionCode установленного приложения."""
    if platform != "android":
        raise RuntimeError("Обновление проверяется только на телефоне")
    from plyer.platforms.android import activity

    info = activity.getPackageManager().getPackageInfo(activity.getPackageName(), 0)
    return int(info.versionCode)


def newer_release(release: dict, installed_code: int) -> UpdateInfo | None:
    """Новый релиз с APK или None. Разбор ответа GitHub без сети."""
    match = _TAG_RE.match(str(release.get("tag_name") or ""))
    if match is None:
        return None
    code = int(match.group("code"))
    if code <= installed_code:
        return None
    apk = next(
        (
            asset
            for asset in release.get("assets") or []
            if str(asset.get("name") or "").endswith(".apk")
            and asset.get("browser_download_url")
        ),
        None,
    )
    if apk is None:
        return None
    return UpdateInfo(
        version_code=code,
        version_name=match.group("name"),
        apk_url=str(apk["browser_download_url"]),
        notes=str(release.get("body") or ""),
    )


def fetch_latest_release() -> dict:
    """Последний опубликованный релиз; пустой словарь, если релизов ещё нет."""
    response = requests.get(
        LATEST_RELEASE_URL,
        headers={"Accept": "application/vnd.github+json"},
        timeout=REQUEST_TIMEOUT,
    )
    if response.status_code == 404:
        return {}
    response.raise_for_status()
    return response.json()  # type: ignore[no-any-return]


def check_update() -> UpdateInfo | None:
    """Новая версия из GitHub Releases или None. Ошибки сети поднимаются наружу."""
    return newer_release(fetch_latest_release(), installed_version_code())


def start_download(apk_url: str) -> int:
    """Ставит APK в очередь DownloadManager и возвращает id загрузки."""
    if platform != "android":
        raise RuntimeError("Обновление устанавливается только на телефоне")

    from jnius import autoclass
    from plyer.platforms.android import activity

    Context = autoclass("android.content.Context")
    Environment = autoclass("android.os.Environment")
    Request = autoclass("android.app.DownloadManager$Request")
    Uri = autoclass("android.net.Uri")

    manager = activity.getSystemService(Context.DOWNLOAD_SERVICE)
    request = Request(Uri.parse(apk_url))
    request.setTitle("На Якоре: обновление")
    request.setMimeType(_APK_MIME)
    request.setNotificationVisibility(Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
    request.setDestinationInExternalFilesDir(
        activity, Environment.DIRECTORY_DOWNLOADS, APK_NAME
    )
    return int(manager.enqueue(request))


def _download_state(download_id: int) -> str:
    """«running», «successful» или «failed»."""
    from jnius import autoclass
    from plyer.platforms.android import activity

    Context = autoclass("android.content.Context")
    DownloadManager = autoclass("android.app.DownloadManager")

    manager = activity.getSystemService(Context.DOWNLOAD_SERVICE)
    query = DownloadManager.Query()
    query.setFilterByStatus(
        DownloadManager.STATUS_SUCCESSFUL | DownloadManager.STATUS_FAILED
    )
    cursor = manager.query(query)
    try:
        id_index = cursor.getColumnIndex(DownloadManager.COLUMN_ID)
        status_index = cursor.getColumnIndex(DownloadManager.COLUMN_STATUS)
        while cursor.moveToNext():
            if int(cursor.getLong(id_index)) != download_id:
                continue
            status = int(cursor.getInt(status_index))
            return "successful" if status == DownloadManager.STATUS_SUCCESSFUL else "failed"
    finally:
        cursor.close()
    return "running"


def open_installer(download_id: int) -> None:
    """Открывает системный установщик с загруженным APK."""
    from jnius import autoclass
    from plyer.platforms.android import activity

    Build = autoclass("android.os.Build$VERSION")
    Context = autoclass("android.content.Context")
    Intent = autoclass("android.content.Intent")
    Uri = autoclass("android.net.Uri")

    if Build.SDK_INT >= 26 and not activity.getPackageManager().canRequestPackageInstalls():
        settings_intent = Intent(
            "android.settings.MANAGE_UNKNOWN_APP_SOURCES",
            Uri.parse("package:" + activity.getPackageName()),
        )
        activity.startActivity(settings_intent)
        raise RuntimeError(
            "Разрешите установку из этого приложения и нажмите «Установить» ещё раз"
        )

    manager = activity.getSystemService(Context.DOWNLOAD_SERVICE)
    uri = manager.getUriForDownloadedFile(download_id)
    if uri is None:
        raise RuntimeError("Файл обновления не найден")
    intent = Intent(Intent.ACTION_VIEW)
    intent.setDataAndType(uri, _APK_MIME)
    intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    activity.startActivity(intent)


def wait_for_download(download_id: int, on_done: Callable[[str], None]) -> None:
    """Ждёт загрузку, открывает установщик и вызывает on_done(ошибка или "")."""

    def poll(_dt: float) -> bool:
        try:
            state = _download_state(download_id)
        except Exception as exc:
            on_done(str(exc))
            return False
        if state == "running":
            return True
        if state == "failed":
            on_done("Не удалось скачать обновление")
            return False
        try:
            open_installer(download_id)
        except Exception as exc:
            on_done(str(exc))
            return False
        on_done("")
        return False

    Clock.schedule_interval(poll, POLL_SECONDS)
