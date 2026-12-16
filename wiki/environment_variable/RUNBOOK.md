# RUNBOOK: окружение процесса на стенде Docker

Пример показывает, как переменная окружения копируется от родителя к потомку, и где у окружения лимиты.

## Окружение

- Linux или macOS с Docker Engine и плагином Docker Compose v2.
- Образ `python:3.12.7-slim` (Python 3.12.7) скачивается автоматически.
- Свободно около 256 МБ памяти. Порты не нужны.
- Файлы в одной папке: `compose.yaml`, `01_shell_export.sh`, `02_python_environ.py`, `03_arg_max.py`. Команды выполняйте из этой папки. Каталог в контейнер не монтируется: код демо подаётся в контейнер через stdin.

## Шаг 1. Поднять стенд

```bash
docker compose -p wiki-environment_variable up -d --wait
```

В выводе сервис `envdemo` в состоянии `Started`/`Running`. Проверка: `docker compose -p wiki-environment_variable ps` показывает его запущенным.

## Шаг 2. export и наследование в shell

```bash
docker compose -p wiki-environment_variable exec -T envdemo /bin/sh -s < 01_shell_export.sh
```

Ожидаем: без `export` дочерний `sh -c` печатает `<не задана>`, после `export` печатает `hello`. Изменение в потомке не меняет значение у родителя. `env -i /usr/bin/env` даёт 0 строк, а `env -i A=1 B=2` показывает в `/proc/.../environ` ровно `A=1` и `B=2`. Шаг прошёл, если все пять блоков напечатаны и код возврата 0.

## Шаг 3. os.environ и subprocess в Python

```bash
docker compose -p wiki-environment_variable exec -T envdemo /usr/local/bin/python - < 02_python_environ.py
```

Ожидаем: потомок видит `from-parent`; с `env={...}` родительская переменная пропадает (`None`); изменение в потомке не меняет родителя; запись числа в `os.environ` даёт `TypeError`. Шаг прошёл, если код возврата 0.

## Шаг 4. Лимиты ARG_MAX и E2BIG

```bash
docker compose -p wiki-environment_variable exec -T envdemo /usr/local/bin/python - < 03_arg_max.py
```

Ожидаем: значения `ARG_MAX` и `RLIMIT_STACK` в читаемых единицах, затем проверка одной большой переменной и ошибка `E2BIG` (Argument list too long) на росте окружения. Конкретные числа зависят от ядра и `RLIMIT_STACK` хоста, у вас они могут отличаться. Шаг прошёл, если ошибка E2BIG появилась и код возврата 0.

## Шаг 5. Остановить стенд

```bash
docker compose -p wiki-environment_variable down -v
```

## Если не так

- `docker: command not found` или нет `docker compose`: установите Docker Engine и плагин Compose v2.
- Не скачивается образ: проверьте доступ к реестру Docker Hub.
- `exec` пишет, что сервис не запущен: повторите шаг 1 и посмотрите `docker compose -p wiki-environment_variable logs`.
- Лимит E2BIG не достигнут за 200 переменных: у хоста очень большой `RLIMIT_STACK`, это нормально, цифры не универсальны.
- Контейнер убит по памяти: проверьте, что `mem_limit` не уменьшали, на тесте нужно до 256 МБ.
