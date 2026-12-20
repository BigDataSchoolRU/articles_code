# RUNBOOK: путь задания Spark от action до задач

## Окружение

- Docker с плагином Compose, свободные порты 4040 и 18080 на 127.0.0.1, около 6 ГБ памяти под контейнеры.
- Python 3 для демо-скриптов.
- Переменные окружения не нужны. Ключей и токенов нет.

## Шаг 1. Зависимости

Что делаем: ставим клиентскую библиотеку для REST-запросов.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Вывод: `Successfully installed requests-2.32.5` и её зависимости. Шаг прошёл, если команда вернула 0.

## Шаг 2. Стенд

Что делаем: поднимаем контейнер для spark-submit и history server.

```bash
docker compose up -d --wait
```

Вывод: оба сервиса `spark` и `history` в состоянии Started. Проверка: `docker compose ps` показывает два работающих контейнера.

## Шаг 3. Два прогона задания

Что делаем: запускаем одно и то же задание с выключенным и включённым AQE. Скрипт печатает `explain("formatted")`, опрашивает REST API живого приложения на порту 4040 и сохраняет итоги.

```bash
.venv/bin/python 01_run_jobs.py
```

Вывод: два блока `=== прогон AQE off/on ===` с деревом планов, строки `sql N: ...` и `live REST: jobs=... stages=... tasks=... shuffle read=... write=...`. Шаг прошёл, если созданы `results_off.json` и `results_on.json`, а код возврата 0. Без AQE в дереве нет `AdaptiveSparkPlan`, с AQE он есть с `isFinalPlan=false` до выполнения.

## Шаг 4. Те же данные из history server

Что делаем: после `spark.stop()` журнал событий закрыт, history server читает его и отдаёт те же числа.

```bash
.venv/bin/python 02_history_compare.py
```

Вывод: таблица с колонками jobs, stages, skipped, tasks, shuffle read, shuffle write и столбцом «совпало с live». Шаг прошёл, если везде «да» и код 0.

## Шаг 5. Задачи самой широкой стадии

Что делаем: смотрим taskList стадии с максимумом задач.

```bash
.venv/bin/python 03_task_list.py
```

Вывод: по строке на режим AQE: номер стадии, число задач, число задач без прочитанных записей и медиана executorRunTime. Шаг прошёл при коде 0.

## Шаг 6. Остановка

```bash
docker compose down -v
```

Вывод: контейнеры и том журнала удалены.

## Если не так

- `нет docker`: установите Docker и плагин Compose.
- Не стартует `spark` или `history`: проверьте, что тег `apache/spark:4.2.1` существует, и порты 4040 и 18080 свободны.
- `history server не показал оба приложения`: журнал ещё не прочитан или задание упало до `spark.stop()`. Подождите и повторите шаг 4, посмотрите `docker compose logs history`.
- Шаг 3 падает: смотрите хвост вывода в сообщении об ошибке. Если в образе нет Python, нужен тег образа с Python.
- Числа не совпадают с live: приложение могло не завершиться штатно, history server покажет его как incomplete.
