# RUNBOOK. Профилирование данных в DuckDB

Демо к Wiki-статье [Data profiling](https://bigdataschool.ru/wiki/data_profiling/).

## Окружение

- Python 3.12 (проверено на 3.12.13), macOS или Linux
- duckdb 1.5.5, pandas 3.0.5 (см. `requirements.txt`)
- Внешних сервисов, ключей и сети не нужно: DuckDB работает внутри процесса Python

## Шаг 1. Окружение

```bash
python3 -m venv .venv
./.venv/bin/python3 -m pip install -r requirements.txt
```

Проверка: `./.venv/bin/python3 -c "import duckdb; print(duckdb.__version__)"` печатает `1.5.5`.

## Шаг 2. Датасет с дефектами

```bash
./.venv/bin/python3 make_dataset.py
```

Ожидаемый вывод: `customers.csv: 800 строк, orders.csv: 5000 строк`. В папке `data/` появятся два CSV.
Генератор детерминирован (`random.seed(42)`), поэтому цифры дальше совпадут с этими.

## Шаг 3. Профиль столбцов

```bash
./.venv/bin/python3 profile_columns.py
```

Что должно быть в выводе:

- `SUMMARIZE orders`: столбец `order_date` определился как `VARCHAR`, а не `DATE`; `amount` имеет отрицательный минимум;
  `approx_unique` для `order_id` больше числа строк (оценка приближённая);
- `SUMMARIZE customers`: у `email` `null_percentage` равен 5.0;
- в частотах `status` шесть значений вместо трёх (`PAID`, `SHIPPED`, `CANCELLED` в верхнем регистре);
- два шаблона телефона (`+9 (999) 999-99-99` 680 и `99999999999` 120) и два шаблона даты (4940 и 60);
- `not_a_date 60`, `negative_amount 20`;
- блок на 10 млн строк с временем `SUMMARIZE`, `count(DISTINCT)` и `approx_count_distinct`. Время зависит от машины.

## Шаг 4. Профиль связей

```bash
./.venv/bin/python3 profile_dependencies.py
```

Что должно быть в выводе:

- кандидаты в ключи: `customers.customer_id` и `customers.phone`; `orders.order_id` ключом не является (4988 уникальных из 5000);
- `duplicated_ids 12`, `rows_affected 24`;
- у каждого из шести городов два региона, нарушающих строк `15`;
- `orphan_orders 25`, `coverage_pct 99.5`.

## Если не так

- `ModuleNotFoundError: duckdb` — скрипт запущен системным `python3`, а не интерпретатором из `.venv`.
- `IO Error: No files found ... data/orders.csv` — не выполнен шаг 2.
- Цифры дефектов отличаются — изменён генератор или версия Python поменяла `random`; перезапустите шаг 2 без правок.
- `approx_unique` отличается от этого RUNBOOK на единицы процентов — это нормально для приближённой оценки на другой версии DuckDB.
