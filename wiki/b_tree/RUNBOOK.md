# RUNBOOK. B-tree индекс в PostgreSQL 18

Статья: https://bigdataschool.ru/wiki/b_tree/

## Окружение

- PostgreSQL 18.x (прогон на 18.4), локальный сервер или контейнер `postgres:18`.
- Contrib-модуль `pageinspect` 1.13, ставится в базу командой `CREATE EXTENSION`, отдельной установки не нужно.
- `psql`, `createdb`, `dropdb` в `PATH`. Параметры подключения берутся из стандартных переменных `PGHOST`, `PGPORT`, `PGUSER`, при необходимости задайте их своими.
- Права суперпользователя: функции `pageinspect` по умолчанию доступны только ему.

## Шаг 1. Проверить сервер и модуль

```bash
psql -X -d postgres -tAc "select version()"
psql -X -d postgres -tAc "select default_version from pg_available_extensions where name='pageinspect'"
```

Ожидается строка `PostgreSQL 18...` и версия `1.13`. Пустой второй ответ значит, что contrib-модули не установлены.

## Шаг 2. Прогнать демо

```bash
./btree_demo.sh > run_output.txt 2>&1; echo rc=$?
```

Скрипт удаляет и создаёт базу `b_tree_demo`, наполняет таблицу `orders` (1 млн строк, около 10 секунд) и прогоняет оба SQL-файла. Ожидается `rc=0`.

## Шаг 3. Сверить устройство индекса

В выводе `btree_structure.sql`:

- `bt_metap` показывает `level = 2`, то есть над листьями два уровня, корень и внутренние страницы.
- `bt_multi_page_stats` даёт одну страницу `r` (корень), около 10 страниц `i` и около 2733 страниц `l`. Листья занимают больше 99% индекса.
- У первого листа `btpo_prev = 0` и `btpo_next = 2`, листья связаны в список.
- Индекс по `customer_id` с дедупликацией около 7 МБ, тот же индекс с `deduplicate_items = off` около 21 МБ.

Номера блоков и точные размеры могут немного отличаться на другой версии и платформе.

## Шаг 4. Сверить планы

В выводе `btree_explain.sql`:

- `WHERE id = 777777` даёт `Index Scan using orders_pkey` и единицы буферов.
- `ORDER BY id DESC LIMIT 5` даёт `Index Scan Backward` без узла `Sort`.
- `count(*)` по диапазону даёт `Index Only Scan` с `Heap Fetches: 0`.
- `WHERE amount = ...` даёт `Seq Scan` по всей таблице, тысячи буферов.
- `WHERE id % 1000 = 7` даёт `Seq Scan`, индекс по `id` не помогает.
- Запрос только по `created_at` к индексу `(customer_id, created_at)` даёт `Index Only Scan` с `Index Searches: 1001`, это skip scan PostgreSQL 18.

## Если не так

- `ERROR: could not open extension control file ".../pageinspect.control"`. Не установлен пакет contrib, на Debian и Ubuntu это `postgresql-contrib`, в образе `postgres:18` он уже есть.
- `ERROR: must be superuser to use raw page functions`. Запускайте под суперпользователем или выдайте `GRANT EXECUTE` на функции `pageinspect`.
- В последнем плане нет строки `Index Searches` и стоит `Seq Scan`. Сервер старше 18, skip scan появился в PostgreSQL 18.
- `dropdb: error: database "b_tree_demo" is being accessed by other users`. Закройте другие сессии к демо-базе.
