# Data profiling

Демо к Wiki-статье «Data profiling»: https://bigdataschool.ru/wiki/data_profiling/

## Файлы

- `make_dataset.py` — генерирует `data/customers.csv` и `data/orders.csv` с семью намеренными дефектами
- `profile_columns.py` — профиль столбцов: `SUMMARIZE`, частоты, шаблоны значений, проверка типа, замер на 10 млн строк
- `profile_dependencies.py` — профиль связей: кандидаты в ключи, зависимость city → region, включение orders.customer_id в customers
- `requirements.txt` — пины версий
- `RUNBOOK.md` — пошаговый запуск с ожидаемым выводом

## Окружение

Python 3.12, duckdb 1.5.5, pandas 3.0.5. Сервисы и ключи не нужны.

## Запуск

```bash
python3 -m venv .venv && ./.venv/bin/python3 -m pip install -r requirements.txt
./.venv/bin/python3 make_dataset.py
./.venv/bin/python3 profile_columns.py
./.venv/bin/python3 profile_dependencies.py
```
