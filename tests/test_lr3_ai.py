"""ЛР3: тести, згенеровані AI, для прогалин набору T0 (первинна відповідь — reports/lr3/t-ai-draft.txt).

Зміни після рев'ю: впорядковано імпорти (ruff I001); у двох тестах `in fields(r)` замінено на точне
порівняння списку полів за ER-07.

Покриває: пари статусів ST-01 і ST-08, атомарність PATCH (PU-07 і DC-06),
точне збереження назви з апострофом (DC-02), межу опису 2000/2001 (DC-03),
PATCH зі значеннями, що вже є в заявці (PU-08).
Кожен випадок перевіряє збережений стан через повторний GET /issues/{id}.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

# --- Допоміжні функції (у стилі tests/test_issues.py) ----------------------------


def create(client, **body):
    body.setdefault("title", "Login fails")
    r = client.post("/issues", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def get(client, issue_id):
    r = client.get(f"/issues/{issue_id}")
    assert r.status_code == 200, r.text
    return r.json()


def fields(r):
    return [d["field"] for d in r.json()["error"]["details"]]


def set_status(client, issue_id, value):
    return client.patch(f"/issues/{issue_id}/status", json={"status": value})


def make_issue_with_status(client, status):
    """Створює заявку і доводить її до потрібного статусу дозволеними переходами."""
    issue = create(client)
    if status == "IN_PROGRESS":
        assert set_status(client, issue["id"], "IN_PROGRESS").status_code == 200
    elif status == "CLOSED":
        assert set_status(client, issue["id"], "CLOSED").status_code == 200  # ST-03
    return get(client, issue["id"])


# --- 1. Пари статусів, яких немає в T0 ---------------------------------------------


@pytest.mark.parametrize(
    "current, requested, expected_code, error_code",
    [
        # ST-01: OPEN -> OPEN, «вже встановлено» -> 200, жодне поле не змінено.
        # Після GET: status == "OPEN", заявка повністю збігається з початковою.
        pytest.param("OPEN", "OPEN", 200, None, id="ST-01_open_to_open"),
        # ST-08: CLOSED -> IN_PROGRESS заборонено -> 409 INVALID_TRANSITION (ER-03).
        # Після GET: status == "CLOSED", заявка повністю збігається з початковою.
        pytest.param("CLOSED", "IN_PROGRESS", 409, "INVALID_TRANSITION",
                     id="ST-08_closed_to_in_progress"),
    ],
)
def test_lr3_status_pairs_not_covered_by_t0(client, current, requested,
                                            expected_code, error_code):
    """Матриця 8.1 (ST-01, ST-08), коди з api-contract §1.1, формат помилки ER-07."""
    before = make_issue_with_status(client, current)
    assert before["status"] == current

    r = set_status(client, before["id"], requested)

    assert r.status_code == expected_code, r.text
    if error_code is None:
        assert r.json()["status"] == current
    else:
        err = r.json()["error"]
        assert err["code"] == error_code
        assert fields(r) == ["status"]

    after = get(client, before["id"])
    assert after["status"] == current
    assert after == before  # «без змін» / «статус і дані не змінено»


# --- 2. Атомарність PATCH: допустиме значення + невідомий виконавець ----------------


def test_lr3_patch_priority_and_unknown_assignee_is_atomic(client):
    """PU-07 + DC-06 (assignee_id лише 1 або 2) -> 422 VALIDATION_ERROR, field assignee_id.

    Дано відкриту заявку з priority "medium" і assignee_id 1.
    Запит {"priority": "high", "assignee_id": 999} -> 422.
    Після GET: priority == "medium", assignee_id == 1, решта полів без змін.
    """
    issue = create(client)
    assert issue["priority"] == "medium"
    r = client.patch(f"/issues/{issue['id']}", json={"assignee_id": 1})
    assert r.status_code == 200, r.text
    before = get(client, issue["id"])
    assert before["status"] == "OPEN"
    assert before["assignee_id"] == 1

    r = client.patch(f"/issues/{issue['id']}",
                     json={"priority": "high", "assignee_id": 999})

    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert fields(r) == ["assignee_id"]  # рев'ю: точний список полів (ER-07)

    after = get(client, issue["id"])
    assert after["priority"] == "medium"
    assert after["assignee_id"] == 1
    assert after == before


# --- 3. Точне збереження допустимої назви --------------------------------------------


@pytest.mark.parametrize(
    "title",
    [
        # DC-02: 3–120 символів, обрізаються лише крайні пробіли.
        # Прямий апостроф U+0027 зберігається як є: без екранування (&#x27;, \')
        # і без заміни на типографський ’. Після GET: title == "O'Brien".
        pytest.param("O'Brien", id="apostrophe"),
        # Контрольна назва без спецсимволів. Після GET: title == "Save button".
        pytest.param("Save button", id="control"),
    ],
)
def test_lr3_title_saved_exactly(client, db_path, title):
    """DC-02, AC-01-01: 201 і title без змін; повторний GET (і після перезапуску, NFR-04/T13)."""
    created = create(client, title=title)
    assert created["title"] == title

    assert get(client, created["id"])["title"] == title

    # Той самий файл БД, новий екземпляр застосунку: значення збережено в SQLite точно.
    with TestClient(create_app(db_path)) as fresh:
        assert get(fresh, created["id"])["title"] == title


# --- 4. Межа опису 2000 / 2001 -------------------------------------------------------


@pytest.mark.parametrize(
    "length, expected_code",
    [
        # DC-03: 2000 символів (верхня межа включно) -> 200.
        # Після GET: description == "d" * 2000, довжина 2000.
        pytest.param(2000, 200, id="2000_ok"),
        # DC-03: 2001 символ -> 422 VALIDATION_ERROR, field description (ER-02).
        # Після GET: description == "" (як при створенні).
        pytest.param(2001, 422, id="2001_rejected"),
    ],
)
def test_lr3_description_length_boundary(client, length, expected_code):
    """DC-03 (0–2000 включно, без нормалізації, D-02), PU-02 / ER-02."""
    issue = create(client)
    assert issue["description"] == ""
    value = "d" * length

    r = client.patch(f"/issues/{issue['id']}", json={"description": value})

    assert r.status_code == expected_code, r.text
    after = get(client, issue["id"])
    if expected_code == 200:
        assert after["description"] == value
        assert len(after["description"]) == 2000
    else:
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"
        assert fields(r) == ["description"]  # рев'ю: точний список полів (ER-07)
        assert after["description"] == ""
        assert after == issue


# --- 5. PATCH зі значеннями, що вже є в заявці (PU-08) -------------------------------


def test_lr3_patch_with_current_values_is_noop_success(client):
    """PU-08, api-contract §1.1: 200; дані фактично не змінюються.

    Після GET: заявка повністю збігається з тією, що була до запиту
    (title, description, priority, assignee_id, status, created_at).
    """
    issue = create(client, title="Save button", description="Steps", priority="low")
    assert client.patch(f"/issues/{issue['id']}", json={"assignee_id": 2}).status_code == 200
    before = get(client, issue["id"])

    same = {
        "title": before["title"],
        "description": before["description"],
        "priority": before["priority"],
        "assignee_id": before["assignee_id"],
    }
    r = client.patch(f"/issues/{issue['id']}", json=same)

    assert r.status_code == 200, r.text
    assert r.json() == before
    assert get(client, issue["id"]) == before
