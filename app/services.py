"""Бізнес-правила (docs/requirements.md §7–§9): BR-xx, ST-xx, PU-xx."""

import sqlite3
from datetime import datetime, timezone

from app import database as db
from app.errors import InvalidTransition, IssueClosed, IssueNotFound, UnknownAssignee
from app.schemas import CommentCreate, IssueCreate, IssueUpdate


def now_utc() -> str:
    """DC-07: ISO 8601, UTC, суфікс Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def list_users(conn: sqlite3.Connection) -> list[dict]:
    return db.fetch_users(conn)


def create_issue(conn: sqlite3.Connection, data: IssueCreate) -> dict:
    """BR-01: статус OPEN, пріоритет за замовчуванням medium, без виконавця."""
    with conn:
        issue_id = db.insert_issue(conn, data.title, data.description, data.priority, now_utc())
    return db.fetch_issue(conn, issue_id)


def get_issue(conn: sqlite3.Connection, issue_id: int) -> dict:
    issue = db.fetch_issue(conn, issue_id)
    if issue is None:
        raise IssueNotFound(issue_id)  # ER-01
    return issue


def matches_status(issue: dict, value: str | None) -> bool:
    """Чистий предикат фільтра status: None — не фільтрувати, інакше точне порівняння (BR-07).

    Варіант студента з гілки «без AI» після виправлення синтаксису; збігається з AI-варіантом
    (обидва — у docs/experiment-lr2.csv).
    """
    return value is None or issue["status"] == value


def matches_priority(issue: dict, value: str | None) -> bool:
    """Чистий предикат фільтра priority: None — не фільтрувати, інакше точне порівняння (BR-07)."""
    return value is None or issue["priority"] == value


def list_issues(conn: sqlite3.Connection, status: str | None = None, priority: str | None = None) -> list[dict]:
    """BR-07: фільтри необов'язкові, разом — логічне AND; для малого набору фільтрація в Python."""
    return [
        issue
        for issue in db.fetch_issues(conn)
        if matches_status(issue, status) and matches_priority(issue, priority)
    ]


def add_comment(conn: sqlite3.Connection, issue_id: int, data: CommentCreate) -> dict:
    """BR-05: коментувати можна будь-яку наявну заявку, зокрема CLOSED."""
    get_issue(conn, issue_id)  # ER-01
    with conn:
        comment_id = db.insert_comment(conn, issue_id, data.author_id, data.text, now_utc())
    return db.fetch_comment(conn, comment_id)


def list_comments(conn: sqlite3.Connection, issue_id: int) -> list[dict]:
    get_issue(conn, issue_id)  # ER-01
    return db.fetch_comments(conn, issue_id)


# §8.1: дозволені переходи (ST-02, ST-03, ST-06); повторення поточного статусу — без змін (BR-04)
ALLOWED_TRANSITIONS = {
    ("OPEN", "IN_PROGRESS"),
    ("OPEN", "CLOSED"),
    ("IN_PROGRESS", "CLOSED"),
}


def change_status(conn: sqlite3.Connection, issue_id: int, new_status: str) -> dict:
    issue = get_issue(conn, issue_id)  # ER-01
    current = issue["status"]
    if new_status == current:  # ST-01, ST-05, ST-09
        return issue
    if (current, new_status) not in ALLOWED_TRANSITIONS:  # ST-04, ST-07, ST-08
        raise InvalidTransition(issue_id, current, new_status)
    with conn:
        db.update_issue_fields(conn, issue_id, {"status": new_status})
    return get_issue(conn, issue_id)


def update_issue(conn: sqlite3.Connection, issue_id: int, data: IssueUpdate) -> dict:
    """PU-01…PU-09: форма вже перевірена схемою; тут — існування, стан і атомарний запис."""
    issue = get_issue(conn, issue_id)  # ER-01
    if issue["status"] == "CLOSED":  # PU-09, D-08
        raise IssueClosed(issue_id)
    changes = data.changes()
    for field in ("title", "description", "priority", "assignee_id"):  # M2: запис по одному полю
        if field not in changes:
            continue
        value = changes[field]
        if field == "assignee_id" and value is not None and value not in (1, 2):
            raise UnknownAssignee(value)
        db.update_issue_fields(conn, issue_id, {field: value})
        conn.commit()
    return get_issue(conn, issue_id)
