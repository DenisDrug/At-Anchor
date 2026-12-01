[app]
# -------------------------------------------------------------------------
# Базовая информация
title = At Anchor
package.name = fishingdiary            # только a-z 0-9 _
package.domain = org.yourname          # произвольный обратный DNS
version = 0.1.0                        # версионирование SemVer

# -------------------------------------------------------------------------
# Исходники и ресурсы
source.dir = .
source.include_exts = py, kv, json, jpg, png, mp4

# Не упаковывать в APK секреты, runtime-БД и служебные каталоги.
source.exclude_dirs = .git, .github, .idea, __pycache__, .venv, venv, tests, docs, backend, harness, .pytest_cache, .ruff_cache
source.exclude_patterns = *.pyc, *.pyo, .DS_Store, .env, *.key, *.pem, *.jks, *.db, *.log, owm_key.txt, backend.json, client.json

# (необязательно) иконки / заставка
# icon.filename     = assets/icons/app_icon.png
# presplash.filename = assets/presplash.png

# -------------------------------------------------------------------------
# Зависимости Python
requirements = \
    python3, \
    kivy==2.3.0, \
    kivymd==1.2.0, \
    requests>=2.31, \
    plyer>=2.1

# -------------------------------------------------------------------------
# Графика и ориентация
orientation = portrait
fullscreen   = 1                       # скрыть статус-бар

# -------------------------------------------------------------------------
# Android-настройки
android.permissions = \
    CAMERA, \
    WRITE_EXTERNAL_STORAGE, \
    READ_EXTERNAL_STORAGE, \
    ACCESS_FINE_LOCATION, \
    ACCESS_COARSE_LOCATION, \
    INTERNET

android.minapi   = 21                  # (Android 5.0)
android.sdk      = 33                  # targeted SDK; перед публикацией в Play обновить до актуального требования API
android.ndk      = 25b
android.arch     = armeabi-v7a, arm64-v8a   # 32-/64-битные ARM

# (опционально) ветка p4a с Python 3.11
# p4a.branch = develop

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
# игнорируемые файлы Git-/SVN-контроля
android.skip_update = True
copy_libs = 1

[buildozer]
log_level   = 2
warn_on_root = 1
# Сбрасывать предыдущую сборку каждый раз
# (0 = быстрее, 1 = чище)
clean_build = 0