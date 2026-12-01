# At Anchor — правила проекта

Мобильный дневник рыбалки: KivyMD-клиент (`main.py`, `screens/`, `ui/`,
`utils/`) и backend (`backend/`) на FastAPI + PostgreSQL.

## Границы

- Клиент должен оставаться работоспособным офлайн: сеть — только через
  `utils/sync.py`, локальные записи пишутся в SQLite.
- Схема PostgreSQL меняется только миграциями Alembic в `backend/migrations/`.
- Контракт API описан в `README.md`; при изменении полей заметки обновляйте
  `backend/app/schemas.py`, `backend/app/models.py` и `utils/sync.py` вместе.
- Секреты (`.env`, ключ OpenWeatherMap, токен API) не коммитятся и не попадают
  в APK.
- Не выполнять commit, push, deploy и сборку APK без явного разрешения.

## Проверки

```bash
python3 -m unittest discover -s tests/client -t . -v  # нужен Kivy (в CI — xvfb-run)
make test      # pytest backend в Docker
make lint      # ruff backend
```

Backend рассчитан на Python 3.12 в контейнере; клиент — на Python 3.10–3.12
(рекомендуется 3.11).
