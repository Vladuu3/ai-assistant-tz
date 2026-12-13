import sqlite3
from contextlib import contextmanager

from .config import db_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    question_index INTEGER NOT NULL,
    slots_json TEXT NOT NULL,
    parameters_json TEXT NOT NULL,
    suggestions_json TEXT NOT NULL,
    narrative_json TEXT NOT NULL,
    model_warning TEXT NOT NULL DEFAULT '',
    docx_path TEXT
);
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    char_count INTEGER NOT NULL,
    ocr_pages INTEGER NOT NULL,
    warnings_json TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
"""


def init_db() -> None:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.executescript(SCHEMA)
        columns = {row[1] for row in connection.execute("PRAGMA table_info(sessions)")}
        if "active_agent" not in columns:
            connection.execute(
                "ALTER TABLE sessions ADD COLUMN active_agent TEXT NOT NULL DEFAULT ''"
            )
        if "agent_json" not in columns:
            connection.execute(
                "ALTER TABLE sessions ADD COLUMN agent_json TEXT NOT NULL DEFAULT '{}'"
            )


@contextmanager
def connection():
    init_db()
    con = sqlite3.connect(db_path())
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
