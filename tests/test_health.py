import sqlite3

from app.main import create_app


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_repeated_init_does_not_duplicate_users(db_path):
    create_app(db_path)
    create_app(db_path)
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT id, name FROM users ORDER BY id").fetchall()
    assert rows == [(1, "Agent A"), (2, "Agent B")]
