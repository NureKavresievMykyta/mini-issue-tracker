# Mini Issue Tracker

Навчальний наскрізний проєкт з дисципліни «Штучний інтелект у програмній інженерії» (ЛР1–ЛР4).
Локальний REST-сервіс обліку заявок (issues) з коментарями, статусами й призначенням виконавця.

**Автор:** Кавресєв Микита, ПЗПІ-23-6

> Навчальний сервіс: лише локальний запуск і синтетичні дані. Автентифікації немає — `author_id` і
> `assignee_id` є посиланнями на довідник із двох тестових користувачів, а не підтвердженням особи.
> Не розміщуйте сервіс у публічній мережі.

## Стан робіт

| Лабораторна | Зміст | Тег |
|---|---|---|
| ЛР1 | Вимоги та проєктування з AI-асистентом | `lab01-spec` |
| ЛР2 | Реалізація API з AI-асистентом і Skill `tracker-slice` (звіт — `docs/lab-02.md`) | `lab02-skill-v0`, `lab02-ai-draft`, `lab02-implemented` |
| ЛР3 | Тестування, мутації M1–M3, виправлення, аналіз безпеки (звіт — `docs/lab-03.md`, артефакти — `reports/lr3/`) | `lab03-verified` |
| ЛР4 | AI-рекомендація (FR-08) | — |

## Встановлення

Перевірено на Python 3.13. Потрібні Python 3.11+ і Git.

```bash
git clone https://github.com/NureKavresievMykyta/mini-issue-tracker.git
cd mini-issue-tracker
python -m venv .venv
```

Активація середовища:

| Система | Команда |
|---|---|
| Windows cmd | `.venv\Scripts\activate.bat` |
| Windows PowerShell | `.venv\Scripts\Activate.ps1` (якщо заборонено політикою — викликайте `.venv\Scripts\python.exe -m ...` без активації) |
| Linux / macOS | `source .venv/bin/activate` |

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-lock.txt
```

## Запуск

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1
```

- API: http://127.0.0.1:8000
- Інтерактивна документація: http://127.0.0.1:8000/docs
- Перевірка: `GET /health` → `{"status": "ok"}`

Дані зберігаються у `data/app.db` (створюється автоматично, у git не потрапляє).
Інший файл БД можна задати змінною `DATABASE_URL=sqlite:///шлях/до/файлу.db`.

## Тести та статичний аналіз

```bash
python -m pytest -q
python -m pytest --cov=app --cov-branch --cov-report=term-missing
python -m ruff check app tests --select E4,E7,E9,F,I
python -m bandit -r app
```

Кожен тест використовує окрему тимчасову БД (`tmp_path`); робочий `data/app.db` тести не створюють і не змінюють.

## Приклад роботи з API

```bash
curl -X POST http://127.0.0.1:8000/issues -H "Content-Type: application/json" -d "{\"title\": \"Login fails\", \"priority\": \"high\"}"
curl -X PATCH http://127.0.0.1:8000/issues/1 -H "Content-Type: application/json" -d "{\"assignee_id\": 2}"
curl -X POST http://127.0.0.1:8000/issues/1/comments -H "Content-Type: application/json" -d "{\"author_id\": 1, \"text\": \"Reproduced\"}"
curl -X PATCH http://127.0.0.1:8000/issues/1/status -H "Content-Type: application/json" -d "{\"status\": \"CLOSED\"}"
curl -X PATCH http://127.0.0.1:8000/issues/1/status -H "Content-Type: application/json" -d "{\"status\": \"OPEN\"}"   # 409
curl "http://127.0.0.1:8000/issues?status=OPEN&priority=high"
```

Повний контракт — [`docs/api-contract.md`](docs/api-contract.md).

## Структура

```
app/
  main.py        create_app(db_path), підключення маршрутів і обробників помилок
  routes.py      9 маршрутів за docs/api-contract.md
  schemas.py     вхідні схеми (суворі типи, заборона невідомих полів)
  services.py    бізнес-правила: переходи статусів, PATCH, фільтри
  database.py    схема SQLite, параметризовані запити
  errors.py      доменні винятки, формат помилок {"error": {...}}
tests/           pytest + TestClient, тимчасова БД для кожного тесту
docs/            специфікація ЛР1, звіти, AI-журнал, протокол експерименту
.agents/skills/tracker-slice/   Skill для AI-агентів (Codex, Copilot, Cursor, Gemini CLI, OpenCode)
.claude/skills/tracker-slice/   копія того самого Skill для Claude Code
```

## Skill `tracker-slice`

Skill задає правило «одна AI-задача — один обмежений diff» для зрізів A–D.
Основна копія — `.agents/skills/tracker-slice/`. Claude Code шукає Skills у `.claude/skills/`,
тому там лежить **копія** (не символьне посилання: на Windows посилання в git працюють ненадійно).
Після зміни Skill обидві копії потрібно синхронізувати.

## Документація

| Файл | Зміст |
|---|---|
| [`docs/requirements.md`](docs/requirements.md) | Єдине джерело істини: FR, NFR, US/AC, контракт даних, стани, PATCH, помилки |
| [`docs/architecture.md`](docs/architecture.md) | Компоненти, модель сутностей, ADR |
| [`docs/api-contract.md`](docs/api-contract.md) | REST API |
| [`docs/traceability.csv`](docs/traceability.csv) | FR → US/AC → зріз → тест |
| [`docs/ai-log.md`](docs/ai-log.md) | Журнал взаємодій з AI |
| [`docs/lab-01.md`](docs/lab-01.md), [`docs/lab-02.md`](docs/lab-02.md), [`docs/lab-03.md`](docs/lab-03.md) | Звіти |
| [`docs/experiment-lr2.csv`](docs/experiment-lr2.csv) | Протокол мікроексперименту ЛР2 |
