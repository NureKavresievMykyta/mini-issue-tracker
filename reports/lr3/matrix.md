# Матриця виявлення мутацій (крок 5)

R0 = 533a3f4 (`lab02-implemented`); T0 = тести з R0 (60 випадків); T1 = 32c3a54 (80 випадків). Кожен тест — окрема тимчасова БД.
Логи: `run-t0-m*.log`, `run-t1-m*.log`, докази: `evidence-t1-m*.log`; контроль підготовки: `mutation-control.log`.

| Версія | Хеш | Виявив T0? | Виявив T1? | Доказ |
|---|---|---|---|---|
| M1. Повторне відкриття | 07b8e5d | так | так | T0/T1: `test_t10_closed_cannot_reopen` — `assert 200 == 409`; T1 також `test_status_matrix_all_nine_pairs[CLOSED-OPEN]`. Контроль: 200, GET → OPEN |
| M2. Частковий PATCH | 90a3eb4 | ні | так | T1: `test_lr3_patch_priority_and_unknown_assignee_is_atomic` — відповідь 422, але GET `priority`: `'high' == 'medium'` хибне; `assignee_id` = 1 до й після |
| M3. Збереження назви | 42155ad | ні | так | T1: `test_lr3_title_saved_exactly[apostrophe]` — `sqlite3.OperationalError: near "Brien": syntax error`; `[control]` пройшов |

MS(T0) = 1 / 3 = 33,3 %; MS(T1) = 3 / 3 = 100 %. Усі три мутації придатні (кожна змінює одну спостережувану поведінку, контрольні запити — `mutation-control.log`).

Чому T0 пропустив M2: атомарний тест T0 (`test_patch_mixed_valid_and_invalid_is_atomic`) поєднує поля, які відхиляє схема ще до сервісу (`priority: "urgent"`), а тест невідомого виконавця (`test_t08_unknown_assignee_rejected`) передає лише `assignee_id` і не читає стан повторно. Чому T0 пропустив M3: у T0 немає назви з апострофом.
