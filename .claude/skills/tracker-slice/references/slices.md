# Зрізи Mini Issue Tracker

Правила не копіюються сюди: кожен зріз посилається на розділи docs/.
Спільне для всіх зрізів: формат помилок і коди — docs/api-contract.md §1.1–§1.2 (ER-07);
порядок перевірок 422 → 404 → 409 — docs/requirements.md §10 (ER-06).

## A. Створення й читання
- Код (app/): schemas.py, services.py, routes.py, database.py
- Тести (tests/): conftest.py, test_issues.py
- Читати: docs/api-contract.md — §2.3 POST /issues, §2.4 GET /issues (без фільтрів), §2.5 GET /issues/{id};
  docs/requirements.md — §6.1 Issue, §6.5 загальні правила типів, BR-01, BR-08
- Критерії: docs/requirements.md §5 — US-01 (AC-01-01…AC-01-04), US-02 (AC-02-04, AC-02-05), US-07 (AC-07-01)
- Сценарії: T01, T02, T03, T13

## B. Зміни й стани
- Код (app/): schemas.py, services.py, routes.py, database.py (запит UPDATE)
- Тести (tests/): test_issues.py
- Читати: docs/api-contract.md — §2.6 PATCH /issues/{id}, §2.7 PATCH /issues/{id}/status;
  docs/requirements.md — §8 життєвий цикл (ST-01…ST-09), §9 правила PATCH (PU-01…PU-10), DC-06
- Критерії: docs/requirements.md §5 — US-03 (AC-03-01…AC-03-04), US-04 (AC-04-01…AC-04-05),
  US-05 (AC-05-01…AC-05-03), US-07 (AC-07-02)
- Сценарії: T07, T08, T09, T10, T14

## C. Коментарі
- Код (app/): schemas.py, services.py, routes.py, database.py (INSERT/SELECT коментарів)
- Тести (tests/): test_comments.py
- Читати: docs/api-contract.md — §2.8 POST /issues/{id}/comments, §2.9 GET /issues/{id}/comments;
  docs/requirements.md — §6.3 Comment, BR-05, BR-08
- Критерії: docs/requirements.md §5 — US-06 (AC-06-01…AC-06-04)
- Сценарії: T11, T12

## D. Фільтри
- Код (app/): schemas.py, services.py, routes.py
- Тести (tests/): test_issues.py
- Читати: docs/api-contract.md — §2.4 GET /issues, параметри status і priority;
  docs/requirements.md — BR-07, D-10, D-11
- Критерії: docs/requirements.md §5 — US-02 (AC-02-01…AC-02-03)
- Сценарії: T04, T05, T06

## E. Рекомендація FR-08 (ЛР4)
- Код (app/): triage.py (класифікатор за правилами, пошук карток, запит, сервіс, агент), providers.py (MockLLM, адаптер LLM),
  routes.py (маршрут triage), main.py (налаштування provider і режиму); дані: data/category_cards.json
- Тести (tests/): test_triage.py; оцінювач: scripts/evaluate_triage.py
- Читати: docs/api-contract.md — §2.10 POST /issues/{id}/triage;
  docs/requirements.md — US-08, §6.4 порада FR-08 (DC-15…DC-17), BR-10…BR-13; docs/architecture.md — ADR-02
- Критерії: docs/requirements.md §5 — US-08 (AC-08-01…AC-08-08)
- Обмеження: провайдер отримує лише текст запиту; не читає файлів, не виконує SQL і не змінює заявок;
  ≤ 1 виклик (базовий режим), ≤ 2 (агент); без мережі в тестах — лише MockLLM
