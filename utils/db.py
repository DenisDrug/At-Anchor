import pathlib
import sqlite3

DB_PATH = pathlib.Path(__file__).parent.parent / 'data' / 'diary.db'


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT, time TEXT, location TEXT,
    tackle TEXT, bait TEXT, groundbait TEXT,
    description TEXT, photo TEXT, video TEXT,
    weather_json TEXT
    )''')
    conn.commit();
    conn.close()


def add_note(**kwargs):
    keys = ','.join(kwargs.keys())
    q = ','.join(['?'] * len(kwargs))
    conn = sqlite3.connect(DB_PATH)
    conn.execute(f'INSERT INTO notes({keys}) VALUES({q})', tuple(kwargs.values()))
    conn.commit();
    conn.close()


def get_note_by_date(date_: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute('SELECT * FROM notes WHERE date=?', (date_,))
    rows = cur.fetchall();
    conn.close()
    return rows
