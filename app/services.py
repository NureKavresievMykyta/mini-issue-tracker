"""Бізнес-правила (docs/requirements.md §7–§9): BR-xx, ST-xx, PU-xx."""

import sqlite3
from datetime import datetime, timezone

from app import database as db
from app.errors import IssueNotFound
from app.schemas import IssueCreate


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


def list_issues(conn: sqlite3.Connection) -> list[dict]:
    return db.fetch_issues(conn)
