import json
import pathlib
import shutil
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone

from utils.preferences import user_data_dir

_LEGACY_DB_PATH = pathlib.Path(__file__).parent.parent / "data" / "diary.db"

_CREATE_NOTES = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT, time TEXT, location TEXT,
    tackle TEXT, bait TEXT, groundbait TEXT,
    description TEXT, fish TEXT, fish_count INTEGER DEFAULT 0,
    length_cm REAL DEFAULT 0, weight_kg REAL DEFAULT 0,
    photo TEXT, video TEXT,
    weather_json TEXT,
    client_id TEXT,
    synced INTEGER NOT NULL DEFAULT 0,
    created_at TEXT
)
"""


def _db_path() -> pathlib.Path:
    """Локальный кэш живёт в приватном каталоге приложения."""
    db_path = user_data_dir() / "diary.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Однократно переносим старую базу из репозитория, если она есть.
    if not db_path.exists() and _LEGACY_DB_PATH.exists():
        shutil.copy2(_LEGACY_DB_PATH, db_path)

    return db_path


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _migrate_schema(conn: sqlite3.Connection) -> None:
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(notes)")}

    if "client_id" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN client_id TEXT")
    if "synced" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN synced INTEGER NOT NULL DEFAULT 0")
    if "created_at" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN created_at TEXT")
    if "fish" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN fish TEXT DEFAULT ''")
    if "fish_count" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN fish_count INTEGER DEFAULT 0")
    if "length_cm" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN length_cm REAL DEFAULT 0")
    if "weight_kg" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN weight_kg REAL DEFAULT 0")
    if "deleted" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN deleted INTEGER NOT NULL DEFAULT 0")

    # Старым заметкам выдаём client_id, чтобы синхронизация была идемпотентной.
    rows = conn.execute(
        "SELECT id FROM notes WHERE client_id IS NULL OR client_id = ''"
    ).fetchall()
    for row in rows:
        conn.execute(
            "UPDATE notes SET client_id = ? WHERE id = ?",
            (str(uuid.uuid4()), row["id"]),
        )

    conn.execute("UPDATE notes SET synced = 0 WHERE synced IS NULL")
    conn.execute("UPDATE notes SET created_at = ? WHERE created_at IS NULL", (_utcnow(),))
    conn.execute("UPDATE notes SET fish = '' WHERE fish IS NULL")
    conn.execute("UPDATE notes SET fish_count = 0 WHERE fish_count IS NULL")
    conn.execute("UPDATE notes SET length_cm = 0 WHERE length_cm IS NULL")
    conn.execute("UPDATE notes SET weight_kg = 0 WHERE weight_kg IS NULL")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ix_notes_client_id ON notes(client_id)"
    )
    conn.execute("CREATE INDEX IF NOT EXISTS ix_notes_date ON notes(date)")


def init_db() -> None:
    with closing(_connect()) as conn, conn:
        conn.execute(_CREATE_NOTES)
        _migrate_schema(conn)


def add_note(
    date: str,
    time: str,
    location: str = "",
    tackle: str = "",
    bait: str = "",
    groundbait: str = "",
    description: str = "",
    fish: str = "",
    fish_count: int = 0,
    length_cm: float = 0.0,
    weight_kg: float = 0.0,
    photo: str = "",
    video: str = "",
    weather_json: str | None = None,
    client_id: str | None = None,
) -> str:
    """Сохраняет заметку локально и возвращает её client_id."""
    client_id = client_id or str(uuid.uuid4())
    with closing(_connect()) as conn, conn:
        conn.execute(
            """
            INSERT INTO notes (
                date, time, location, tackle, bait, groundbait,
                description, fish, fish_count, length_cm, weight_kg,
                photo, video, weather_json,
                client_id, synced, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                date,
                time,
                location,
                tackle,
                bait,
                groundbait,
                description,
                fish,
                int(fish_count or 0),
                float(length_cm or 0.0),
                float(weight_kg or 0.0),
                photo,
                video,
                weather_json,
                client_id,
                _utcnow(),
            ),
        )
    return client_id


def get_note_by_date(date_: str) -> list[sqlite3.Row]:
    with closing(_connect()) as conn:
        return conn.execute(
            "SELECT * FROM notes WHERE date = ? AND deleted = 0 ORDER BY time, id",
            (date_,),
        ).fetchall()


def delete_note(client_id: str) -> None:
    """Помечает улов удалённым; сервер узнает об этом при синхронизации."""
    with closing(_connect()) as conn, conn:
        conn.execute(
            "UPDATE notes SET deleted = 1, synced = 0 WHERE client_id = ?",
            (client_id,),
        )


def pending_notes() -> list[dict]:
    """Заметки и удаления, которые ещё не принял сервер."""
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT * FROM notes WHERE synced = 0 ORDER BY date, time, id"
        ).fetchall()
    return [dict(row) for row in rows]


def mark_synced(client_ids: list[str]) -> None:
    if not client_ids:
        return
    placeholders = ",".join("?" * len(client_ids))
    with closing(_connect()) as conn, conn:
        # Принятые сервером удаления больше не нужны на телефоне.
        conn.execute(
            f"DELETE FROM notes WHERE deleted = 1 AND client_id IN ({placeholders})",
            tuple(client_ids),
        )
        conn.execute(
            f"UPDATE notes SET synced = 1 WHERE client_id IN ({placeholders})",
            tuple(client_ids),
        )


def apply_server_notes(notes: list[dict]) -> None:
    """Применяет заметки сервера: сервер — источник истины."""
    with closing(_connect()) as conn, conn:
        for note in notes:
            client_id = str(note.get("client_id") or "").strip()
            if not client_id:
                continue

            if note.get("deleted"):
                conn.execute("DELETE FROM notes WHERE client_id = ?", (client_id,))
                continue

            weather = note.get("weather")
            weather_json = (
                json.dumps(weather, ensure_ascii=False)
                if isinstance(weather, dict)
                else None
            )
            values = (
                note.get("date") or "",
                note.get("time") or "",
                note.get("location") or "",
                note.get("tackle") or "",
                note.get("bait") or "",
                note.get("groundbait") or "",
                note.get("description") or "",
                note.get("fish") or "",
                int(note.get("fish_count") or 0),
                float(note.get("length_cm") or 0.0),
                float(note.get("weight_kg") or 0.0),
                note.get("photo") or "",
                note.get("video") or "",
                weather_json,
                note.get("created_at") or _utcnow(),
                client_id,
            )

            updated = conn.execute(
                """
                UPDATE notes SET
                    date = ?, time = ?, location = ?, tackle = ?, bait = ?,
                    groundbait = ?, description = ?, fish = ?, fish_count = ?,
                    length_cm = ?, weight_kg = ?, photo = ?, video = ?,
                    weather_json = ?, created_at = ?, synced = 1, deleted = 0
                WHERE client_id = ?
                """,
                values,
            )
            if updated.rowcount == 0:
                conn.execute(
                    """
                    INSERT INTO notes (
                        date, time, location, tackle, bait, groundbait,
                        description, fish, fish_count, length_cm, weight_kg,
                        photo, video, weather_json,
                        created_at, client_id, synced
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    values,
                )


def note_count() -> int:
    with closing(_connect()) as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM notes WHERE deleted = 0").fetchone()
    return int(row["total"])


def recent_notes(limit: int = 50) -> list[sqlite3.Row]:
    with closing(_connect()) as conn:
        return conn.execute(
            """
            SELECT * FROM notes WHERE deleted = 0
            ORDER BY date DESC, time DESC, id DESC LIMIT ?
            """,
            (int(limit),),
        ).fetchall()


def notes_by_location(location: str) -> list[sqlite3.Row]:
    """Все уловы для точки; сравнение без учёта регистра и пробелов."""
    name = str(location or "").strip()
    if not name:
        return []
    with closing(_connect()) as conn:
        return conn.execute(
            """
            SELECT * FROM notes
            WHERE deleted = 0 AND TRIM(COALESCE(location, '')) = ? COLLATE NOCASE
            ORDER BY date DESC, time DESC, id DESC
            """,
            (name,),
        ).fetchall()


def locations() -> list[dict]:
    """Сводка по местам: число записей, рыб и дата последнего улова."""
    with closing(_connect()) as conn:
        rows = conn.execute(
            """
            SELECT
                TRIM(location) AS location,
                COUNT(*) AS catches,
                COALESCE(SUM(fish_count), 0) AS fish_count,
                MAX(date) AS last_date
            FROM notes
            WHERE deleted = 0 AND TRIM(COALESCE(location, '')) <> ''
            GROUP BY TRIM(location) COLLATE NOCASE
            ORDER BY last_date DESC, location COLLATE NOCASE
            """
        ).fetchall()
    return [dict(row) for row in rows]
