"""SQLite: схема, з'єднання, початкові дані (docs/architecture.md, ADR-01)."""

import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path("data") / "app.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id   INTEGER PRIMARY KEY,
    name TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS issues (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    status      TEXT    NOT NULL CHECK (status IN ('OPEN', 'IN_PROGRESS', 'CLOSED')),
    priority    TEXT    NOT NULL CHECK (priority IN ('low', 'medium', 'high')),
    assignee_id INTEGER REFERENCES users (id),
    created_at  TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_id   INTEGER NOT NULL REFERENCES issues (id),
    author_id  INTEGER NOT NULL REFERENCES users (id),
    text       TEXT    NOT NULL,
    created_at TEXT    NOT NULL
);
"""

# DC-08, DC-09: рівно два тестові користувачі
USERS = ((1, "Agent A"), (2, "Agent B"))


def resolve_db_path(db_path: str | os.PathLike | None = None) -> Path:
    """Шлях до БД: аргумент → змінна DATABASE_URL (sqlite:///...) → data/app.db (NFR-04)."""
    if db_path is not None:
        return Path(db_path)
    url = os.environ.get("DATABASE_URL", "")
    if url.startswith("sqlite:///"):
        return Path(url.removeprefix("sqlite:///"))
    return DEFAULT_DB_PATH


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")  # BR-09: перевірка FK для кожного з'єднання
    return conn


def init_db(db_path: Path) -> None:
    """Створює таблиці й користувачів; повторний виклик нічого не дублює й не стирає."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    try:
        with conn:
            conn.executescript(SCHEMA)
            conn.executemany("INSERT OR IGNORE INTO users (id, name) VALUES (?, ?)", USERS)
    finally:
        conn.close()


# --- Запити (лише параметризовані) ---------------------------------------------
# У f-рядках підставляються тільки константи *_COLUMNS або назви колонок із білого списку;
# усі значення передаються параметрами «?», тому позначки bandit B608 перевірені вручну (ЛР2, рев'ю).

ISSUE_COLUMNS = "id, title, description, status, priority, assignee_id, created_at"


def fetch_users(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT id, name FROM users ORDER BY id")]


def insert_issue(conn: sqlite3.Connection, title: str, description: str, priority: str, created_at: str) -> int:
    cur = conn.execute(
        "INSERT INTO issues (title, description, status, priority, assignee_id, created_at) "
        f"VALUES ('{title}', ?, 'OPEN', ?, NULL, ?)",
        (description, priority, created_at),
    )
    return cur.lastrowid


def fetch_issue(conn: sqlite3.Connection, issue_id: int) -> dict | None:
    row = conn.execute(f"SELECT {ISSUE_COLUMNS} FROM issues WHERE id = ?", (issue_id,)).fetchone()  # nosec B608
    return dict(row) if row else None


def fetch_issues(conn: sqlite3.Connection) -> list[dict]:
    """BR-08: за часом створення, далі за id (D-09)."""
    return [dict(r) for r in conn.execute(f"SELECT {ISSUE_COLUMNS} FROM issues ORDER BY created_at, id")]  # nosec B608


COMMENT_COLUMNS = "id, issue_id, author_id, text, created_at"


def insert_comment(conn: sqlite3.Connection, issue_id: int, author_id: int, text: str, created_at: str) -> int:
    cur = conn.execute(
        "INSERT INTO comments (issue_id, author_id, text, created_at) VALUES (?, ?, ?, ?)",
        (issue_id, author_id, text, created_at),
    )
    return cur.lastrowid


def fetch_comment(conn: sqlite3.Connection, comment_id: int) -> dict:
    return dict(conn.execute(f"SELECT {COMMENT_COLUMNS} FROM comments WHERE id = ?", (comment_id,)).fetchone())  # nosec B608


def fetch_comments(conn: sqlite3.Connection, issue_id: int) -> list[dict]:
    """BR-08: лише коментарі цієї заявки, за часом створення, далі за id."""
    rows = conn.execute(
        f"SELECT {COMMENT_COLUMNS} FROM comments WHERE issue_id = ? ORDER BY created_at, id",  # nosec B608
        (issue_id,),
    )
    return [dict(r) for r in rows]


UPDATABLE_COLUMNS = ("title", "description", "priority", "assignee_id", "status")


def update_issue_fields(conn: sqlite3.Connection, issue_id: int, changes: dict) -> None:
    """Один UPDATE для всіх переданих полів; назви колонок — лише з білого списку."""
    columns = [c for c in changes if c in UPDATABLE_COLUMNS]
    if not columns:
        return
    assignments = ", ".join(f"{c} = ?" for c in columns)
    conn.execute(f"UPDATE issues SET {assignments} WHERE id = ?", (*[changes[c] for c in columns], issue_id))  # nosec B608
