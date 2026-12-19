"""Коментарі: зріз C (сценарії T11, T12)."""

import sqlite3

import pytest


@pytest.fixture
def issue(client):
    return client.post("/issues", json={"title": "Login fails"}).json()


def test_t11_valid_comment_created_and_listed_in_order(client, issue):
    """T11, AC-06-01."""
    url = f"/issues/{issue['id']}/comments"
    r1 = client.post(url, json={"author_id": 1, "text": "  Reproduced  "})
    r2 = client.post(url, json={"author_id": 2, "text": "Fixed"})
    assert r1.status_code == r2.status_code == 201
    first = r1.json()
    assert first["issue_id"] == issue["id"]
    assert first["author_id"] == 1
    assert first["text"] == "Reproduced"
    assert first["created_at"].endswith("Z")
    assert client.get(url).json() == [first, r2.json()]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"author_id": 1, "text": ""}, "text"),
        ({"author_id": 1, "text": "   "}, "text"),
        ({"author_id": 1, "text": "x" * 1001}, "text"),
        ({"author_id": 5, "text": "Hello"}, "author_id"),
        ({"author_id": "1", "text": "Hello"}, "author_id"),
        ({"text": "Hello"}, "author_id"),
    ],
)
def test_t11_invalid_comment_rejected(client, issue, db_path, body, field):
    """T11, AC-06-03: порожній текст, межа 1000, невідомий автор → 422 без збереження."""
    r = client.post(f"/issues/{issue['id']}/comments", json=body)
    assert r.status_code == 422
    assert field in [d["field"] for d in r.json()["error"]["details"]]
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM comments").fetchone()[0] == 0


def test_comment_text_boundary_1000(client, issue):
    assert client.post(f"/issues/{issue['id']}/comments", json={"author_id": 2, "text": "x" * 1000}).status_code == 201


def test_t12_comment_for_missing_issue_is_404(client):
    """T12, AC-06-04."""
    assert client.post("/issues/999/comments", json={"author_id": 1, "text": "Hi"}).status_code == 404
    assert client.get("/issues/999/comments").status_code == 404


def test_t12_comment_on_closed_issue_allowed(client, issue, db_path):
    """T12, AC-06-02. Статус задається напряму в БД, щоб тест не залежав від зрізу B."""
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE issues SET status = 'CLOSED' WHERE id = ?", (issue["id"],))
    r = client.post(f"/issues/{issue['id']}/comments", json={"author_id": 2, "text": "Closed but noted"})
    assert r.status_code == 201


def test_comments_belong_only_to_their_issue(client, issue):
    other = client.post("/issues", json={"title": "Other issue"}).json()
    client.post(f"/issues/{other['id']}/comments", json={"author_id": 1, "text": "Elsewhere"})
    assert client.get(f"/issues/{issue['id']}/comments").json() == []
