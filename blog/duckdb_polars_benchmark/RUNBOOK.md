# RUNBOOK: бенчмарк DuckDB и Polars

## Окружение

- Linux или macOS, Python 3.10+, 8 ГБ RAM и около 2 ГБ свободного диска.
- Docker не нужен.
- Необязательные переменные: `BENCH_THREADS` (число потоков для обоих движков, по умолчанию min(4, ядра)), `BENCH_ROWS` (строк в событиях, по умолчанию 10 млн). Ключей и токенов не требуется.

Все файлы пишутся в текущий каталог: `data/`, `results/`, `tmp/`.

## Шаг 0. Установка

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Ожидаем `Successfully installed duckdb-2.0.0 polars-2.1.0 pyarrow-21.0.0`. Если таких версий нет на PyPI, поставьте последние стабильные и зафиксируйте их выводом шага 8.

## Шаг 1. Генерация данных

```bash
.venv/bin/python 01_generate_data.py
```

В выводе размеры `data/events.parquet`, `data/events.csv`, `data/users.parquet` и число row groups. CSV в несколько раз больше Parquet. Шаг прошёл, если код возврата 0 и три файла есть.

## Шаги 2-6. Пять сценариев

```bash
.venv/bin/python 02_csv_aggregate.py
.venv/bin/python 03_parquet_pushdown.py
.venv/bin/python 04_groupby_high_cardinality.py
.venv/bin/python 05_join.py
.venv/bin/python 06_memory_limited.py
```

Каждый скрипт печатает медиану из пяти запусков (прогрев отброшен), сами запуски, строку `сверка ...: совпадает` и `быстрее: <движок>, разрыв xN`. Результат пишется в `results/sN_*.json`. Шаг 3 дополнительно печатает строки плана DuckDB с фильтрами в PARQUET_SCAN и план Polars с SELECTION внутри скана: это и есть predicate/projection pushdown. Шаг 6 печатает `DuckDB memory_limit` (в прогоне 244.1 MiB), время DuckDB с лимитом и без, Polars `collect()` и `collect(engine='streaming')`.

Прошёл, если код 0 и есть `совпадает`.

## Шаг 7. Обмен через Arrow

```bash
.venv/bin/python 07_arrow_exchange.py
```

Ожидаем время `pl.from_arrow` в миллисекундах при сотнях MiB данных и строку `обмен через Arrow: ok`.

## Шаг 8. Стенд

```bash
.venv/bin/python 08_env_report.py
```

CPU, RAM, число потоков (polars `thread_pool_size` должен совпасть с `BENCH_THREADS`) и pip freeze.

## Шаг 9. Сводка

```bash
.venv/bin/python 09_summary.py
```

Таблица пяти сценариев, затем `наибольший разрыв: ...` и полные EXPLAIN ANALYZE DuckDB и explain() Polars для этого сценария. Сравните операторы чтения: где разрыв, там обычно разный путь чтения, а не ядро.

## Если не так

- `нет файла data/...`: не выполнен шаг 1 или он запущен из другого каталога.
- `РАСХОЖДЕНИЕ`: движки посчитали разное, цифрам времени верить нельзя; проверьте, что данные не перегенерировались между шагами.
- Шаг 1 падает по памяти: уменьшите `BENCH_ROWS=2000000`.
- Шаг 6 падает с out-of-memory в DuckDB: лимит действует только на buffer manager, поднимите `LIMIT` в скрипте.
- `thread_pool_size` не равен `BENCH_THREADS`: Polars импортирован раньше, чем выставлена переменная; запускайте скрипты отдельно, а не из одного интерпретатора.
- Большой разброс запусков: закройте фоновые задачи, на ноутбуке включите питание от сети.
