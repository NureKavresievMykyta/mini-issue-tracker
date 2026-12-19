"""ЛР3: доповнення набору T1 після рев'ю AI-тестів (код — AI-агент, рішення про сценарії — у docs/ai-log.md)."""

import pytest

STATUSES = ("OPEN", "IN_PROGRESS", "CLOSED")

# docs/requirements.md §8.1: усі 9 пар (поточний, запитаний) → HTTP-код
MATRIX = {
    ("OPEN", "OPEN"): 200,  # ST-01
    ("OPEN", "IN_PROGRESS"): 200,  # ST-02
    ("OPEN", "CLOSED"): 200,  # ST-03
    ("IN_PROGRESS", "OPEN"): 409,  # ST-04
    ("IN_PROGRESS", "IN_PROGRESS"): 200,  # ST-05
    ("IN_PROGRESS", "CLOSED"): 200,  # ST-06
    ("CLOSED", "OPEN"): 409,  # ST-07
    ("CLOSED", "IN_PROGRESS"): 409,  # ST-08
    ("CLOSED", "CLOSED"): 200,  # ST-09
}


def create(client, **body):
    body.setdefault("title", "Login fails")
    r = client.post("/issues", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def issue_in(client, status):
    issue = create(client)
    if status != "OPEN":
        path = ["IN_PROGRESS"] if status == "IN_PROGRESS" else ["CLOSED"]
        for step in path:
            assert client.patch(f"/issues/{issue['id']}/status", json={"status": step}).status_code == 200
    return client.get(f"/issues/{issue['id']}").json()


@pytest.mark.parametrize(("current", "requested"), list(MATRIX), ids=lambda v: v)
def test_status_matrix_all_nine_pairs(client, current, requested):
    """AC-04-01…AC-04-05, ST-01…ST-09: код відповіді та статус у повторному GET для кожної пари."""
    before = issue_in(client, current)
    r = client.patch(f"/issues/{before['id']}/status", json={"status": requested})
    expected_code = MATRIX[(current, requested)]
    assert r.status_code == expected_code, r.text
    after = client.get(f"/issues/{before['id']}").json()
    if expected_code == 200:
        assert after["status"] == requested
        assert {k: v for k, v in after.items() if k != "status"} == {k: v for k, v in before.items() if k != "status"}
    else:
        assert r.json()["error"]["code"] == "INVALID_TRANSITION"
        assert after == before


def test_patch_title_with_apostrophe_saved_exactly(client):
    """DC-02, PU-02: апостроф проходить і шлях UPDATE без спотворення."""
    issue = create(client, title="Save button")
    r = client.patch(f"/issues/{issue['id']}", json={"title": "O'Brien's report"})
    assert r.status_code == 200
    assert client.get(f"/issues/{issue['id']}").json()["title"] == "O'Brien's report"


def test_comment_text_with_apostrophe_saved_exactly(client):
    """DC-13, AC-06-01: апостроф у тексті коментаря зберігається точно."""
    issue = create(client)
    r = client.post(f"/issues/{issue['id']}/comments", json={"author_id": 1, "text": "It's O'Brien's bug"})
    assert r.status_code == 201
    assert client.get(f"/issues/{issue['id']}/comments").json()[0]["text"] == "It's O'Brien's bug"


def test_student_scenario_description_change_keeps_title(client):
    """Сценарій студента (Кавресєв М.): «створити заявку, змінити опис і перевірити, що назва не змінилася».

    Код тесту — AI-агент. PU-01, PU-02, AC-03-01: змінюється лише description, решта полів — як до PATCH.
    """
    issue = create(client, title="Save button", description="Old text", priority="high")
    r = client.patch(f"/issues/{issue['id']}", json={"description": "New text"})
    assert r.status_code == 200
    after = client.get(f"/issues/{issue['id']}").json()
    assert after["description"] == "New text"
    assert after["title"] == "Save button"
    assert {k: v for k, v in after.items() if k != "description"} == {k: v for k, v in issue.items() if k != "description"}
