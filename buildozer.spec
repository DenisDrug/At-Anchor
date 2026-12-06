[app]
# -------------------------------------------------------------------------
# Базовая информация
title = На Якоре
# package.name: только a-z 0-9 _
package.name = app
# произвольный обратный DNS; итоговый id — com.atanchor.app
package.domain = com.atanchor
# версионирование SemVer
version = 1.0.0
# versionCode для Android. Публикация релиза (CI) подставляет номер запуска,
# чтобы код всегда рос; приложение сравнивает его с установленным.
android.numeric_version = 1
# Релизный артефакт — подписанный APK (по умолчанию buildozer собирает aab).
android.release_artifact = apk

# -------------------------------------------------------------------------
# Исходники и ресурсы
source.dir = .
source.include_exts = py, kv, json, jpg, png, mp4, ttf, otf

# Не упаковывать в APK секреты, runtime-БД и служебные каталоги.
source.exclude_dirs = .git, .github, .idea, __pycache__, .venv, venv, tests, docs, backend, harness, p4a-recipes, .pytest_cache, .ruff_cache
source.exclude_patterns = *.pyc, *.pyo, .DS_Store, .env, *.key, *.pem, *.jks, *.db, *.log, owm_key.txt, backend.json, client.json

# (необязательно) иконки / заставка
# icon.filename     = assets/icons/app_icon.png
# presplash.filename = assets/presplash.png

# -------------------------------------------------------------------------
# Зависимости Python. Kivy 2.3.1 собирается с CPython 3.13; Python 3.14
# для этой связки ещё не поддерживается. Версии фиксируем явно.
requirements = python3==3.13.18, hostpython3==3.13.18, kivy==2.3.1, kivymd==1.2.0, pillow, requests>=2.31, plyer>=2.1

# -------------------------------------------------------------------------
# Графика и ориентация
orientation = portrait
# скрыть статус-бар
fullscreen = 1

# -------------------------------------------------------------------------
# Android-настройки
android.permissions = CAMERA, WRITE_EXTERNAL_STORAGE, READ_EXTERNAL_STORAGE, ACCESS_FINE_LOCATION, ACCESS_COARSE_LOCATION, INTERNET, REQUEST_INSTALL_PACKAGES

# Android 7.0
android.minapi = 24
# target SDK (Android 16)
android.api = 36
# NDK, рекомендованный p4a.
android.ndk = 28c
# 64-/32-битные ARM
android.archs = arm64-v8a, armeabi-v7a
# авто-принятие лицензий SDK в CI
android.accept_sdk_license = True

# Зафиксированный p4a: Python 3.13, Kivy 2.3.1 и исправления dependency
# resolution. Коммит закреплён по SHA, чтобы сборка была воспроизводимой.
p4a.branch = develop
p4a.commit = 699e62353398b08aaa18eb6695b6cc49c4628f69

# Локальный рецепт KivyMD: патч .kv и установка без зависимостей из PyPI.
p4a.local_recipes = p4a-recipes

# Если нужно release-подпись, распакуйте и пропишите:
# android.release_keystore = keystore.jks
# android.release_keystore_pass = ***
# android.release_keyalias = fishing
# android.release_keyalias_pass = ***

# -------------------------------------------------------------------------
# iOS (для briefcase) — можно удалить, если не планируете
# ios.kivy_ios_url = https://github.com/kivy/kivy-ios

# -------------------------------------------------------------------------
# Прочее
# Не пропускать установку/обновление компонентов Android SDK в CI.
android.skip_update = False
android.copy_libs = 1

[buildozer]
log_level = 2
warn_on_root = 1
# Сбрасывать предыдущую сборку каждый раз
# (0 = быстрее, 1 = чище)
clean_build = 0
