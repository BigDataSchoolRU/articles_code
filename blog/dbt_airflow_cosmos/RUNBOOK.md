# RUNBOOK: dbt-проект как DAG Airflow через Cosmos

## Окружение

- Linux или macOS, Python 3.12, доступ в интернет для pip (режим VIRTUALENV ставит dbt в отдельный venv).
- Docker не нужен: SQLite для метаданных Airflow, DuckDB для данных.
- Переменные выставлять не обязательно: демо задают `AIRFLOW_HOME`, `AIRFLOW__CORE__DAGS_FOLDER`, `DBT_PROJECT_DIR`, `DBT_BIN`, `DUCKDB_PATH`, `COSMOS_VENV_DIR`, `DBT_CORE_PIN`, `DBT_DUCKDB_PIN`, `AIRFLOW__COSMOS__CACHE_DIR` сами. Телеметрия выключена через `DO_NOT_TRACK` и `SCARF_NO_ANALYTICS`.
- Версии в `requirements.txt` закреплены точно. Если pip не может собрать набор вместе, смотрите раздел «если не так».

## Шаг 1. Установка

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

В выводе: `Successfully installed ...` с apache-airflow, astronomer-cosmos, dbt-core, dbt-duckdb. Шаг прошёл, если `pip` вернул код 0.

## Шаг 2. Проект и DAG

```bash
.venv/bin/python 01_prepare_project.py
```

В выводе: список созданных файлов `dbt_project/...` и четыре DAG, последняя строка `готово: проект и DAG на месте`.

## Шаг 3. dbt без Airflow

```bash
.venv/bin/python 02_dbt_build_plain.py
```

В выводе: итог `dbt build`, число строк в `customers` и `orders`, размер `data/jaffle.duckdb`, строка `manifest.json найден`. Шаг прошёл при коде 0.

## Шаг 4. Airflow и число задач

```bash
.venv/bin/python 03_airflow_init_tasks.py
```

В выводе: для каждого DAG число задач и их идентификаторы. У `bash_dbt_build_dag` ровно 1 задача, у Cosmos-DAG больше.

## Шаг 5. LOCAL и DbtTaskGroup

```bash
.venv/bin/python 04_run_local_and_taskgroup.py
```

В выводе: хвост лога и строки `<dag>: rc=0, N с, задач M`.

## Шаг 6. VIRTUALENV

```bash
.venv/bin/python 05_run_virtualenv.py
```

В выводе: два запуска, холодный (создаётся venv) и тёплый. Оба с `rc=0`. Время запусков сравните сами: в нашем прогоне второй запуск с готовым venv быстрее не стал. Без доступа к PyPI первый запуск не пройдёт, демо покажет причину и пойдёт дальше.

## Шаг 7. BashOperator и таблица

```bash
.venv/bin/python 06_run_bashoperator_compare.py
```

В выводе: таблица DAG, число задач и секунды. Строка `примечание` под таблицей это предположение о причине разницы, отдельно её не замеряли.

## Шаг 8. Упавшая модель и перезапуск

```bash
.venv/bin/python 07_failure_and_rerun.py
```

В выводе: прогон со сломанной `stg_orders` с `rc` не ноль и строками ошибки, затем перезапуск одной задачи и полный перезапуск с `rc=0`, последняя строка `восстановление подтверждено`.

## Если не так

- **pip не находит версию или конфликт зависимостей.** Пины сверены с PyPI 19.12.2026. Если набор не встаёт, уточните доступные релизы на PyPI (apache-airflow 3.x, astronomer-cosmos, dbt-core 1.12.x, dbt-duckdb) и поправьте `requirements.txt`.
- **`ModuleNotFoundError: lib`.** Запускайте демо как `.venv/bin/python NN_name.py` из каталога статьи.
- **DAG не импортируется, `tasks list` падает.** Шаг 4 импортирует каждый DAG-файл отдельно и печатает причину. Частая причина: другое имя параметра в вашей версии Cosmos.
- **`dbt build` падает с `DUCKDB_PATH`.** Запускайте шаг 3 через демо, оно задаёт переменную.
- **Блокировка файла DuckDB.** Закройте другие процессы, открывшие `data/jaffle.duckdb`.
- **VIRTUALENV долго стартует.** Первый запуск ставит пакеты из PyPI, нужен интернет.
