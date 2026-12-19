# Mini Issue Tracker — API-контракт

> Бізнес-правила, валідація полів, матриця станів і правила часткового оновлення визначені лише в
> [`requirements.md`](requirements.md). Цей документ задає їхнє відображення на HTTP: маршрути, поля, коди й приклади.
> Посилання виду `DC-02`, `ST-07`, `PU-05` ведуть на відповідні правила.

## 1. Загальні положення

- Базова адреса локально: `http://localhost:8000`; інтерактивна документація: `GET /docs` (генерує FastAPI).
- Формат тіл запитів і відповідей: `application/json; charset=utf-8`.
- Час — рядок ISO 8601 в UTC із суфіксом `Z` (DC-07).
- Автентифікації немає (межа ідентифікації — `requirements.md`, розділ 1).

### 1.1 Коди відповідей

Кожна ситуація з каталогу `ER` має рівно один HTTP-код.

| Код | Коли | Правило |
|---|---|---|
| `200 OK` | Успішне читання; успішна зміна; операція «вже встановлено / без змін» | ER-05, BR-04, PU-08 |
| `201 Created` | Створено заявку або коментар | ER-05 |
| `404 Not Found` | Заявки з указаним `id` не існує | ER-01 |
| `409 Conflict` | Заборонений перехід статусу або редагування закритої заявки | ER-03, ST-04, ST-07, ST-08, PU-09 |
| `422 Unprocessable Content` | Некоректні дані: тип, межі, enum, `null`, невідоме поле, порожнє тіло, невалідний JSON, нецілий `id` у шляху, некоректні значення фільтрів | ER-02, DC-T1…DC-T3, PU-04…PU-07, PU-10 |

`400` не використовується: усі помилки форми запиту, зокрема невалідний JSON, повертають `422` (єдиний код для ER-02).
Порядок перевірок у разі кількох проблем — ER-06: `422` → `404` → `409`.

### 1.2 Формат помилки (ER-07)

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      { "field": "title", "reason": "length after trimming must be 3..120, got 2" }
    ]
  }
}
```

| `error.code` | HTTP | `details` |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Список `{field, reason}`; `field` — назва поля тіла, параметра запиту або шляху |
| `ISSUE_NOT_FOUND` | 404 | `[]` |
| `INVALID_TRANSITION` | 409 | `[{"field": "status", "reason": "CLOSED -> OPEN is not allowed"}]` |
| `ISSUE_CLOSED` | 409 | `[]` — редагування закритої заявки |

### 1.3 Представлення ресурсів

**Issue**

```json
{
  "id": 1,
  "title": "Login fails",
  "description": "",
  "status": "OPEN",
  "priority": "medium",
  "assignee_id": null,
  "created_at": "2026-12-19T09:30:00Z"
}
```

**Comment**

```json
{ "id": 1, "issue_id": 1, "author_id": 1, "text": "Reproduced", "created_at": "2026-12-19T09:35:00Z" }
```

**User**

```json
{ "id": 1, "name": "Agent A" }
```

---

## 2. Маршрути

| # | Метод і шлях | Призначення | FR |
|---|---|---|---|
| 1 | `GET /health` | Технічна перевірка запуску | NFR-01 |
| 2 | `GET /users` | Два тестові користувачі | FR-05, FR-06 |
| 3 | `POST /issues` | Створити заявку | FR-01 |
| 4 | `GET /issues` | Список із фільтрами `status`, `priority` (AND) | FR-02 |
| 5 | `GET /issues/{id}` | Одна заявка | FR-02 |
| 6 | `PATCH /issues/{id}` | Часткова зміна `title`, `description`, `priority`, `assignee_id` | FR-03, FR-05 |
| 7 | `PATCH /issues/{id}/status` | Окрема зміна статусу | FR-04 |
| 8 | `POST /issues/{id}/comments` | Додати коментар | FR-06 |
| 9 | `GET /issues/{id}/comments` | Коментарі заявки | FR-06 |
| 10 | `POST /issues/{id}/triage` | Порада AI / правил без зміни заявки (ЛР4) | FR-08 |

---

### 2.1 `GET /health`

- **Вхід:** немає.
- **Успіх:** `200` → `{"status": "ok"}`.
- **Помилки:** немає (якщо сервер не запущений, відповіді немає).

### 2.2 `GET /users`

- **Вхід:** немає.
- **Успіх:** `200` → масив із двох User, упорядкований за `id`:
  `[{"id": 1, "name": "Agent A"}, {"id": 2, "name": "Agent B"}]`.
- **Помилки:** немає.

### 2.3 `POST /issues`

- **Тіло:**

  | Поле | Обов'язкове | Правило |
  |---|---|---|
  | `title` | так | DC-02 |
  | `description` | ні (типово `""`) | DC-03 |
  | `priority` | ні (типово `"medium"`) | DC-05 |

  Будь-які інші поля (`status`, `assignee_id`, `id`, `created_at`, невідомі) → `422` (D-05, D-06).
- **Успіх:** `201` → Issue (BR-01). Заголовок `Location: /issues/{id}`.
- **Помилки:** `422` — порушення DC-02, DC-03, DC-05, DC-T1…DC-T3.

**Приклад успіху**

```http
POST /issues
Content-Type: application/json

{ "title": "  Login fails  ", "priority": "high" }
```

```http
HTTP/1.1 201 Created
Location: /issues/1

{ "id": 1, "title": "Login fails", "description": "", "status": "OPEN",
  "priority": "high", "assignee_id": null, "created_at": "2026-12-19T09:30:00Z" }
```

**Приклад помилки**

```http
POST /issues
Content-Type: application/json

{ "title": "ab", "priority": "High" }
```

```http
HTTP/1.1 422 Unprocessable Content

{ "error": { "code": "VALIDATION_ERROR", "message": "Request validation failed",
  "details": [
    { "field": "title", "reason": "length after trimming must be 3..120, got 2" },
    { "field": "priority", "reason": "must be one of: low, medium, high" }
  ] } }
```

### 2.4 `GET /issues`

- **Query (необов'язкові):** `status` — DC-04; `priority` — DC-05. Обидва разом — AND (BR-07). Невідомі параметри ігноруються (D-10); порожнє значення (`?status=`) → `422` (D-11).
- **Успіх:** `200` → масив Issue в порядку BR-08; якщо нічого не знайдено — `[]` (ER-04).
- **Помилки:** `422` — недопустиме значення `status` або `priority` (`field`: `status` / `priority`).

**Приклад:** `GET /issues?status=OPEN&priority=high` → `200` `[ { "id": 1, "title": "Login fails", "status": "OPEN", "priority": "high", ... } ]`

### 2.5 `GET /issues/{id}`

- **Path:** `id` — ціле.
- **Успіх:** `200` → Issue.
- **Помилки:** `422` — `id` не є цілим; `404` — заявки немає (ER-01).

### 2.6 `PATCH /issues/{id}`

- **Path:** `id` — ціле.
- **Тіло:** JSON-об'єкт з принаймні одним із полів `title` (DC-02), `description` (DC-03), `priority` (DC-05),
  `assignee_id` (DC-06). Семантика «відсутнє поле / null / порожнє тіло / невідоме поле / атомарність» — **PU-01…PU-10**.
- **Успіх:** `200` → оновлена Issue (повний ресурс після зміни).
- **Помилки:**
  - `422` — PU-04, PU-05, PU-06, PU-07, PU-10, порушення DC-02/03/05/06;
  - `404` — заявки немає;
  - `409` `ISSUE_CLOSED` — заявка має `CLOSED` (PU-09).

**Приклад успіху (зняття призначення та зміна пріоритету)**

```http
PATCH /issues/1
Content-Type: application/json

{ "assignee_id": null, "priority": "low" }
```

```http
HTTP/1.1 200 OK

{ "id": 1, "title": "Login fails", "description": "", "status": "OPEN",
  "priority": "low", "assignee_id": null, "created_at": "2026-12-19T09:30:00Z" }
```

### 2.7 `PATCH /issues/{id}/status`

- **Path:** `id` — ціле.
- **Тіло:** `{"status": "<OPEN | IN_PROGRESS | CLOSED>"}` — лише поле `status`, обов'язкове (DC-04, DC-T2, DC-T3).
- **Успіх:** `200` → Issue після операції. Для «вже встановлено» (ST-01, ST-05, ST-09) — `200`, ресурс без змін.
- **Помилки:**
  - `422` — відсутній або недопустимий `status`, зайві поля;
  - `404` — заявки немає;
  - `409` `INVALID_TRANSITION` — ST-04, ST-07, ST-08.

Повна матриця результатів — `requirements.md`, розділ 8.1.

**Приклад успіху**

```http
PATCH /issues/1/status
Content-Type: application/json

{ "status": "IN_PROGRESS" }
```

```http
HTTP/1.1 200 OK

{ "id": 1, "title": "Login fails", "description": "", "status": "IN_PROGRESS",
  "priority": "low", "assignee_id": null, "created_at": "2026-12-19T09:30:00Z" }
```

**Приклад помилки (ST-07)**

```http
PATCH /issues/1/status
Content-Type: application/json

{ "status": "OPEN" }
```

```http
HTTP/1.1 409 Conflict

{ "error": { "code": "INVALID_TRANSITION",
  "message": "Issue 1 is CLOSED; transition to OPEN is not allowed",
  "details": [ { "field": "status", "reason": "CLOSED -> OPEN is not allowed" } ] } }
```

### 2.8 `POST /issues/{id}/comments`

- **Path:** `id` — ціле.
- **Тіло:** `author_id` — обов'язкове (DC-12); `text` — обов'язкове (DC-13). Інші поля → `422`.
- **Успіх:** `201` → Comment. Дозволено й для закритої заявки (BR-05).
- **Помилки:** `422` — порушення DC-12, DC-13, DC-T1, DC-T3; `404` — заявки немає.

**Приклад успіху**

```http
POST /issues/1/comments
Content-Type: application/json

{ "author_id": 2, "text": "Fixed in build 1.0.3" }
```

```http
HTTP/1.1 201 Created

{ "id": 1, "issue_id": 1, "author_id": 2, "text": "Fixed in build 1.0.3",
  "created_at": "2026-12-19T10:05:00Z" }
```

**Приклад помилки**

```http
POST /issues/1/comments
Content-Type: application/json

{ "author_id": 3, "text": "   " }
```

```http
HTTP/1.1 422 Unprocessable Content

{ "error": { "code": "VALIDATION_ERROR", "message": "Request validation failed",
  "details": [
    { "field": "author_id", "reason": "must be one of: 1, 2" },
    { "field": "text", "reason": "length after trimming must be 1..1000, got 0" }
  ] } }
```

### 2.9 `GET /issues/{id}/comments`

- **Path:** `id` — ціле.
- **Успіх:** `200` → масив Comment цієї заявки в порядку BR-08; якщо коментарів немає — `[]`.
- **Помилки:** `422` — `id` не є цілим; `404` — заявки немає.

### 2.10 `POST /issues/{id}/triage` (ЛР4)

Маршрут, запланований у ЛР1 як `/ai-suggestion`, у ЛР4 названо `/triage` за методичкою; семантика не змінилася
(ADR-02: порада не змінює заявку).

- **Path:** `id` — ціле. **Тіло:** не потрібне (назва й опис беруться із заявки).
- **Успіх:** `200` → об'єкт:

  | Поле | Значення |
  |---|---|
  | `issue_id` | ID заявки |
  | `suggestion` | `{"category", "priority", "summary"}` — DC-15…DC-17 |
  | `source` | `llm`, `mock` або `rule_based` — джерело фінальної поради |
  | `fallback_used`, `error_code` | `false`, `null` — порада від провайдера; `true` і `timeout` / `invalid_output` / `unavailable` / `disabled` — резервна порада за правилами |
  | `needs_review` | завжди `true` |
  | `retrieved_card_ids` | ID карток, тексти яких справді передано провайдеру; інакше `[]` |
  | `latency_ms` | виміряний час обробки, ≥ 0 |

- **Помилки:** `422` — `id` не є цілим; `404` — заявки немає (провайдера не викликають).

**Приклад (provider=disabled)**

```http
POST /issues/1/triage
```

```http
HTTP/1.1 200 OK

{ "issue_id": 1,
  "suggestion": { "category": "frontend", "priority": "low",
                  "summary": "Після кліку на кнопку Help іконка зміщується на один піксель; усі дії працюють." },
  "source": "rule_based", "fallback_used": true, "error_code": "disabled",
  "needs_review": true, "retrieved_card_ids": [], "latency_ms": 2 }
```
