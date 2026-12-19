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


# --- Зріз B ----------------------------------------------------------------------


def set_status(client, issue_id, value):
    return client.patch(f"/issues/{issue_id}/status", json={"status": value})


def test_t07_partial_patch_keeps_missing_fields(client):
    """T07, AC-03-01, PU-01, PU-02."""
    issue = create(client, title="Login fails", description="x")
    r = client.patch(f"/issues/{issue['id']}", json={"priority": "high"})
    assert r.status_code == 200
    assert r.json() == {**issue, "priority": "high"}


@pytest.mark.parametrize("body", [{"title": None}, {"priority": None}, {"description": None}])
def test_t07_null_for_non_nullable_fields_rejected(client, body):
    """T07, PU-04."""
    issue = create(client)
    r = client.patch(f"/issues/{issue['id']}", json=body)
    assert r.status_code == 422
    assert client.get(f"/issues/{issue['id']}").json() == issue


def test_patch_mixed_valid_and_invalid_is_atomic(client):
    """AC-03-02, PU-07: жодна зміна не зберігається."""
    issue = create(client)
    r = client.patch(f"/issues/{issue['id']}", json={"title": "New title", "priority": "urgent"})
    assert r.status_code == 422
    assert client.get(f"/issues/{issue['id']}").json() == issue


def test_t08_assign_and_unassign(client):
    """T08, AC-05-01, AC-05-02, PU-03."""
    issue = create(client)
    r = client.patch(f"/issues/{issue['id']}", json={"assignee_id": 2})
    assert r.status_code == 200 and r.json()["assignee_id"] == 2
    r = client.patch(f"/issues/{issue['id']}", json={"assignee_id": None})
    assert r.status_code == 200 and r.json()["assignee_id"] is None


@pytest.mark.parametrize("value", [3, 0, "1", True])
def test_t08_unknown_assignee_rejected(client, value):
    """T08, AC-05-03."""
    issue = create(client)
    r = client.patch(f"/issues/{issue['id']}", json={"assignee_id": value})
    assert r.status_code == 422
    assert fields(r) == ["assignee_id"]


def test_t09_allowed_transitions_and_repeat(client):
    """T09, AC-04-01, AC-04-03, AC-04-04."""
    a = create(client)
    assert set_status(client, a["id"], "IN_PROGRESS").json()["status"] == "IN_PROGRESS"
    r = set_status(client, a["id"], "IN_PROGRESS")
    assert r.status_code == 200 and r.json()["status"] == "IN_PROGRESS"
    assert set_status(client, a["id"], "CLOSED").json()["status"] == "CLOSED"
    assert set_status(client, a["id"], "CLOSED").status_code == 200
    b = create(client, title="Close directly")
    assert set_status(client, b["id"], "CLOSED").status_code == 200


def test_t10_closed_cannot_reopen(client):
    """T10, AC-04-02, ST-07."""
    issue = create(client)
    set_status(client, issue["id"], "CLOSED")
    r = set_status(client, issue["id"], "OPEN")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_TRANSITION"
    assert client.get(f"/issues/{issue['id']}").json()["status"] == "CLOSED"


def test_in_progress_cannot_go_back_and_unknown_status(client):
    """AC-04-05, ST-04."""
    issue = create(client)
    set_status(client, issue["id"], "IN_PROGRESS")
    assert set_status(client, issue["id"], "OPEN").status_code == 409
    assert set_status(client, issue["id"], "DONE").status_code == 422


def test_closed_issue_cannot_be_edited(client):
    """AC-03-04, PU-09."""
    issue = create(client)
    set_status(client, issue["id"], "CLOSED")
    r = client.patch(f"/issues/{issue['id']}", json={"priority": "low"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "ISSUE_CLOSED"


@pytest.mark.parametrize("body", [{}, {"foo": "bar"}, {"status": "CLOSED"}])
def test_t14_empty_unknown_or_status_field_rejected(client, body):
    """T14, AC-03-03, PU-05, PU-06."""
    issue = create(client)
    r = client.patch(f"/issues/{issue['id']}", json=body)
    assert r.status_code == 422
    assert client.get(f"/issues/{issue['id']}").json() == issue


# --- Додано під час рев'ю AI-чернетки зрізу B -----------------------------------


@pytest.mark.parametrize("raw", ['{"title": "New title"', '["title"]', '"text"'])
def test_patch_non_object_or_invalid_json_rejected(client, raw):
    """PU-10, AC-07-02: невалідний JSON, масив або рядок замість об'єкта → 422 без змін."""
    issue = create(client)
    r = client.patch(f"/issues/{issue['id']}", content=raw, headers={"Content-Type": "application/json"})
    assert r.status_code == 422
    assert client.get(f"/issues/{issue['id']}").json() == issue


def test_patch_wrong_type_rejected_without_changes(client):
    """AC-07-02, DC-T1."""
    issue = create(client)
    r = client.patch(f"/issues/{issue['id']}", json={"priority": 1})
    assert r.status_code == 422
    assert fields(r) == ["priority"]
    assert client.get(f"/issues/{issue['id']}").json() == issue


def test_check_order_validation_before_not_found(client):
    """ER-06: форма запиту (422) перевіряється раніше за існування заявки (404)."""
    assert client.patch("/issues/999", json={}).status_code == 422
    assert client.patch("/issues/999", json={"priority": "low"}).status_code == 404
    assert client.patch("/issues/999/status", json={"status": "CLOSED"}).status_code == 404


# --- Зріз D ----------------------------------------------------------------------


@pytest.fixture
def four_issues(client):
    """Чотири заявки з різними комбінаціями status × priority."""
    a = create(client, title="Open high", priority="high")
    b = create(client, title="Open low", priority="low")
    c = create(client, title="Closed high", priority="high")
    d = create(client, title="Progress low", priority="low")
    set_status(client, c["id"], "CLOSED")
    set_status(client, d["id"], "IN_PROGRESS")
    return {k: client.get(f"/issues/{v['id']}").json() for k, v in zip("abcd", (a, b, c, d))}


def ids(r):
    return [i["id"] for i in r.json()]


def test_t04_status_filter_alone(client, four_issues):
    """T04, AC-02-02."""
    i = four_issues
    assert ids(client.get("/issues?status=OPEN")) == [i["a"]["id"], i["b"]["id"]]
    set_status(client, i["d"]["id"], "CLOSED")
    r = client.get("/issues?status=IN_PROGRESS")
    assert r.status_code == 200 and r.json() == []


def test_t05_priority_filter_and_invalid_values(client, four_issues):
    """T05, AC-02-03, D-10, D-11."""
    i = four_issues
    assert ids(client.get("/issues?priority=low")) == [i["b"]["id"], i["d"]["id"]]
    for query in ("priority=urgent", "priority=High", "status=open", "status=", "priority="):
        r = client.get(f"/issues?{query}")
        assert r.status_code == 422, query
        assert fields(r) == [query.split("=")[0]]
    assert len(client.get("/issues?foo=bar").json()) == 4


def test_t06_two_filters_return_intersection(client, four_issues):
    """T06, AC-02-01: лише перетин (AND), а не об'єднання."""
    i = four_issues
    assert ids(client.get("/issues?status=OPEN&priority=high")) == [i["a"]["id"]]
    assert client.get("/issues?status=CLOSED&priority=low").json() == []
