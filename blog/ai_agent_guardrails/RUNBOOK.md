# RUNBOOK: guardrails для AI-агента на Pydantic и SQLite

## Окружение

- Python 3.10 или новее, sqlite3 из стандартной библиотеки.
- Docker, LLM и ключи API не нужны: tool_call подставные.
- Переменные окружения выставлять не нужно.

## Шаг 1. Ставим зависимости

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

В выводе: `Successfully installed ... pydantic-2.14.4 ... pytest-8.3.4`. Шаг прошёл, если `.venv/bin/python -c "import pydantic; print(pydantic.VERSION)"` печатает `2.14.4`.

## Шаг 2. Allowlist и валидация

```bash
.venv/bin/python 01_validation_allowlist.py
```

В выводе: `unknown_tool` для `drop_table`, `invalid_arguments` с `extra_forbidden` для лишнего поля `sql`, с `greater_than_equal` для `order_id=0`. Последняя строка: `итог: все вызовы отработали как ожидалось`.

## Шаг 3. Read-only SQLite

```bash
.venv/bin/python 02_readonly_sqlite.py
```

В выводе: `DELETE -> OperationalError: attempt to write a readonly database`, строка про попытку без `uri=True` и число строк в orders больше нуля.

## Шаг 4. Лимит шагов

```bash
.venv/bin/python 03_agent_loop_limit.py
```

В выводе: `status=done steps=3` для нормального сценария и `status=step_limit steps=8 MAX_STEPS=8 tool_calls=8` для зацикливания.

## Шаг 5. Подтверждённая идемпотентная запись

```bash
.venv/bin/python 04_confirmed_write.py
```

В выводе: `confirmation_required`, затем `created`, затем `duplicate_ignored`, `строк в refunds: 1`, а вызов через dispatch даёт `unknown_tool`.

## Шаг 6. Обрезка ответа

```bash
.venv/bin/python 05_truncation_json.py
```

В выводе: размер полного ответа в КБ, `по символам: JSONDecodeError`, `структурно: ... truncated=True`, длина не больше 4000 символов.

## Шаг 7. pytest

```bash
.venv/bin/python 06_pytest_run.py
```

В выводе: версии python3, sqlite3 и pydantic, девять строк `PASSED`, итог `9 passed` и время прогона. Код возврата 0.

## Если не так

- `ModuleNotFoundError: pydantic` — запускаете не тем интерпретатором, используйте `.venv/bin/python`.
- В шаге 3 запись прошла — проверьте, что `open_readonly` подключается через URI `mode=ro` с `uri=True`. В эталонном прогоне попытка без `uri=True` тоже закончилась `OperationalError: attempt to write a readonly database`, поэтому эта строка вывода не доказывает, что флаг нужен.
- `attempt to write a readonly database` в шаге 5 — каталог `data/` недоступен на запись; запускайте из каталога с правом записи.
- pytest пишет про cache — флаг `-p no:cacheprovider` уже стоит; проверьте версию pytest 8.3.4.
