"""Заявки: зрізи A, B, D (сценарії T01–T10, T13, T14 з методички ЛР2)."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def create(client, **body):
    body.setdefault("title", "Login fails")
    r = client.post("/issues", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def fields(r):
    return [d["field"] for d in r.json()["error"]["details"]]


# --- Зріз A ----------------------------------------------------------------------


def test_t01_create_minimal_body(client):
    """T01, AC-01-01."""
    r = client.post("/issues", json={"title": "Login fails"})
    assert r.status_code == 201
    issue = r.json()
    assert isinstance(issue["id"], int)
    assert issue["status"] == "OPEN"
    assert issue["priority"] == "medium"
    assert issue["description"] == ""
    assert issue["assignee_id"] is None
    assert issue["created_at"].endswith("Z")
    assert r.headers["location"] == f"/issues/{issue['id']}"


@pytest.mark.parametrize(
    ("title", "expected"),
    [(" ab ", 422), ("  abc  ", 201), ("x" * 120, 201), ("x" * 121, 422)],
)
def test_t02_title_length_after_trim(client, title, expected):
    """T02, AC-01-02, AC-01-03: межі 2/3/120/121 після обрізання пробілів."""
    r = client.post("/issues", json={"title": title})
    assert r.status_code == expected
    if expected == 201:
        assert r.json()["title"] == title.strip()
    else:
        assert fields(r) == ["title"]
        assert client.get("/issues").json() == []


@pytest.mark.parametrize("body", [{"title": "Valid", "status": "CLOSED"}, {"title": "Valid", "priority": "High"},
                                  {"title": "Valid", "assignee_id": 1}, {"title": 123}])
def test_create_rejects_forbidden_or_invalid_fields(client, body):
    """AC-01-04, D-05, D-06, DC-T1."""
    r = client.post("/issues", json=body)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get("/issues").json() == []


def test_t03_list_and_details_match_created(client):
    """T03, AC-02-04, AC-02-05."""
    a = create(client, title="First issue", priority="high")
    b = create(client, title="Second issue", description="details")
    assert client.get("/issues").json() == [a, b]
    assert client.get(f"/issues/{b['id']}").json() == b
    r = client.get("/issues/999")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "ISSUE_NOT_FOUND"
    assert client.get("/issues/abc").status_code == 422


def test_t13_data_survives_restart(db_path):
    """T13, AC-07-01, NFR-02: новий екземпляр застосунку з тим самим файлом БД."""
    with TestClient(create_app(db_path)) as first:
        issue = create(first, title="Persistent issue")
    with TestClient(create_app(db_path)) as second:
        assert second.get(f"/issues/{issue['id']}").json() == issue


def test_users_directory(client):
    assert client.get("/users").json() == [{"id": 1, "name": "Agent A"}, {"id": 2, "name": "Agent B"}]
