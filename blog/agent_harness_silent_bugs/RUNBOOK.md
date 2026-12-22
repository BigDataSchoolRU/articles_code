# RUNBOOK: тесты обвязки агента на fake-модели LangChain

## Окружение

- Python 3.10+ (проверьте `python3 --version`), доступ к PyPI.
- Docker, API-ключи и переменные окружения не нужны: модель подменена fake-классом.

## Шаг 1. Установить пакеты

Что делаем: создаём виртуальное окружение и ставим точные версии.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip freeze | grep -iE "^(langchain|langgraph|pytest)=="
```

В выводе: строки `langchain==1.4.7`, `langgraph==1.2.19`, `pytest==8.4.2`. Шаг прошёл, если все три на месте.

## Шаг 2. Базовый путь: tool-calling цикл

Что делаем: прогоняем два ответа fake-модели (AIMessage с tool_calls и финальный).

```bash
.venv/bin/python 01_tool_loop_tests.py
```

В выводе: `2 passed` и последняя строка `OK: tool-calling цикл проверен, 2 passed`. Код возврата 0.

## Шаг 3. Тихие сбои в pytest

Что делаем: тесты на исчерпание итератора, повтор FakeListChatModel, отсутствие bind_tools, thread_id.

```bash
.venv/bin/python 02_silent_bugs_tests.py
```

В выводе: `5 passed`. Тесты проходят, потому что утверждают именно сбойное поведение.

## Шаг 4. Наблюдаемое поведение без pytest

```bash
.venv/bin/python 03_silent_bugs_observed.py
```

В выводе: ответы `['a', 'b', 'a', 'b']` у FakeListChatModel, исключение на втором вызове GenericFakeChatModel, `NotImplementedError` у bind_tools, число сообщений 4 при общем thread_id и 2 при разном. Код возврата 0.

## Шаг 5. Фикстура на module scope

```bash
.venv/bin/python 04_module_scope_fixture.py
```

В выводе: строка `FAILED` с именем `test_second` и причиной `StopIteration`, `1 failed, 1 passed` и строка `OK: ...`. Демо создаёт каталог `scope_demo/` в текущей папке.

## Если не так

- `ModuleNotFoundError: harness`: запускайте демо из каталога статьи, командой `.venv/bin/python <файл>`.
- `ImportError` при импорте `create_agent`: проверьте, что установлен `langchain==1.4.7`, а не старая линия.
- `NotImplementedError` на `bind_tools` в своём коде: используйте подкласс `ToolFakeModel` из `harness/fakes.py`.
- Тест падает со `StopIteration` или `RuntimeError`: итератор ответов исчерпан, дайте фикстуре function scope или добавьте ответы.
- Другое число сообщений в шаге 4: проверьте, что оба хода используют один и тот же `thread_id` и один экземпляр агента с `InMemorySaver`.
