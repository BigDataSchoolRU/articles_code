# RUNBOOK: dbt slim CI на state и defer (dbt-core 1.11.2, dbt-duckdb 1.10.0)

## Окружение

Python 3.10+, без Docker и без внешних сервисов. Переменные окружения не нужны. Все файлы пишутся в `work/` текущего каталога, учебный проект лежит в `shop/` и не меняется.

## Шаг 0. Установка

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/dbt --version
```

В выводе `Core: installed: 1.11.2` и плагин `duckdb: 1.10.0`. Шаг прошёл, если версии совпали.

## Шаг 1. Production-прогон

```bash
.venv/bin/python 01_prod_build.py
```

В выводе `Completed successfully` и `OK: work/01_prod/prod-artifacts/manifest.json не пуст`. Код возврата 0.

## Шаг 2. Что выберет state:modified

```bash
.venv/bin/python 02_state_modified_ls.py
```

Ожидаем: `state:modified: ['int_orders_enriched']`, `state:modified+` добавляет `mart_customer_revenue`, `+state:modified+` добавляет `stg_orders` и `stg_customers`, а `mart_payment_methods` не попадает никуда.

## Шаг 3. Slim build с --defer

```bash
.venv/bin/python 03_slim_build_defer.py
```

В выводе скомпилированный SQL с `"prod"."stg_orders"`, строка `объекты в схеме ci: ['int_orders_enriched', 'mart_customer_revenue']` и время полного и slim-прогона (замер вашей машины).

## Шаг 4. Ловушка: --state на файл

```bash
.venv/bin/python 04_state_points_to_file.py
```

Ожидаем `OK:` с описанием, как dbt отреагировал: ошибкой или неверной выборкой.

## Шаг 5. Повтор упавшего через result:error+

```bash
.venv/bin/python 05_retry_result_error.py
```

Первый build падает, `result:error+` выбирает только `mart_customer_revenue` и её тесты, повтор после исправления даёт `OK: повтор через result:error+ прошёл`.

## Шаг 6. --defer против --favor-state

```bash
.venv/bin/python 06_favor_state.py
```

Ожидаем `defer: stg_orders -> схема ci` и `favor-state: stg_orders -> схема prod`.

## Если не так

- `No module named dbt`: пакеты ставились не в тот venv, запускайте через `.venv/bin/python`.
- `Could not set lock on file`: файл `warehouse.duckdb` открыт другим процессом (например, DBeaver), закройте его.
- Выборка шага 2 содержит все модели: `--state` указывает не на каталог с `manifest.json` или артефакт перезаписан собственным `target/`.
- В шаге 6 обе ветки дают `prod`: в ci нет `stg_orders`, проверьте, что первый `dbt run` прошёл с rc=0.
- Версия dbt отличается от 1.11.2: поведение `--favor-state` менялось, сверяйтесь с issue dbt-core #10836.
